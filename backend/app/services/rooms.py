"""Creating, joining and leaving rooms."""

import secrets
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import func
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.game_engine import MIN_PLAYERS
from app.models import (
    Game,
    GamePlayer,
    GameRoom,
    RemovalVote,
    RoomInvitation,
    RoomMode,
    RoomStatus,
)
from app.repositories import rooms as queries
from app.services.errors import RoomError, RoomErrorCode
from app.services.games import (
    check_access,
    count_removal_votes,
    expire_turn,
    forfeit,
    lock_game,
)

# No 0, 1, I or O, which are easily confused when someone types the code.
CODE_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
CODE_LENGTH = 8

# A quick game waits this long for more players after the second one comes.
QUICK_START_DELAY = timedelta(seconds=15)
# Longer than the pause between two updates of an open connection, each of which marks the player.
MAX_ABSENCE = timedelta(seconds=25)
# A room whose game never starts is closed after this long without any change, so that the game does
# not begin with people who sat down the day before.
MAX_ROOM_IDLE = timedelta(hours=12)
# After a game, the players have this long to begin another one.
MAX_REPLAY_WAIT = timedelta(minutes=10)


@dataclass(frozen=True, slots=True)
class RoomInfo:
    room: GameRoom
    code: str
    player_count: int


@dataclass(frozen=True, slots=True)
class JoinedRoom(RoomInfo):
    is_new: bool  # False if the user was already in the room


async def open_private_room(db: AsyncSession, owner_id: int) -> RoomInfo:
    """Return the user's open private room, or create one."""
    await queries.lock_user(db, owner_id)
    room = await queries.find_open_private_room(db, owner_id)
    return await _describe_or_create(db, room, GameRoom(owner_id=owner_id, mode=RoomMode.PRIVATE))


async def open_group_room(db: AsyncSession, owner_id: int, chat_id: int) -> RoomInfo:
    """Return the group's active room, or create one. A group has one room at a time."""
    await queries.lock_chat(db, chat_id)
    room = await queries.find_active_group_room(db, chat_id)
    new_room = GameRoom(owner_id=owner_id, mode=RoomMode.GROUP, telegram_chat_id=chat_id)
    return await _describe_or_create(db, room, new_room)


async def quick_play(db: AsyncSession, user_id: int) -> RoomInfo:
    """Seat the user with other waiting players. The game starts by itself."""
    await queries.lock_quick_play(db)
    room = await queries.find_own_quick_room(db, user_id)
    room = room or await queries.find_waiting_quick_room(db)
    if room is None:
        new_room = GameRoom(owner_id=user_id, mode=RoomMode.QUICK)
        return await _describe_or_create(db, None, new_room)
    info = await _enter(db, room, user_id)
    await queries.mark_seen(db, room, user_id)
    return info


async def join_room(db: AsyncSession, user_id: int, code: str) -> JoinedRoom:
    found = await find_room(db, code)
    # The lock makes simultaneous joins take turns, so a room cannot overfill.
    room = await queries.lock_room(db, found.id)
    if room is None:
        raise RoomError(RoomErrorCode.NOT_FOUND)
    return await _enter(db, room, user_id)


async def _enter(db: AsyncSession, room: GameRoom, user_id: int) -> JoinedRoom:
    """Give the user a seat, unless they have one. The room must be locked."""
    if room.status is RoomStatus.CLOSED:
        raise RoomError(RoomErrorCode.CLOSED)
    taken = await queries.get_taken_seats(db, room)
    invitation_code = await queries.get_code(db, room)
    member = await queries.get_membership(db, room, user_id)
    if member and member.left_at is None:
        return JoinedRoom(room, invitation_code, len(taken), is_new=False)
    if member and member.removed_at:
        raise RoomError(RoomErrorCode.REMOVED)
    if room.status is RoomStatus.PLAYING:
        raise RoomError(RoomErrorCode.PLAYING)
    if len(taken) >= room.max_players:
        raise RoomError(RoomErrorCode.FULL)

    seat = min(set(range(room.max_players)) - set(taken))
    if member:
        member.seat, member.left_at, member.joined_at = seat, None, func.now()
    else:
        db.add(GamePlayer(room_id=room.id, user_id=user_id, seat=seat))
    _plan_start(room, len(taken) + 1)
    await db.flush()
    await queries.announce(db, room)
    return JoinedRoom(room, invitation_code, len(taken) + 1, is_new=True)


async def find_room(db: AsyncSession, code: str) -> GameRoom:
    room = await queries.find_room_by_code(db, code.strip().upper())
    if room is None:
        raise RoomError(RoomErrorCode.NOT_FOUND)
    return room


async def is_seated(db: AsyncSession, room: GameRoom, user_id: int) -> bool:
    return await _find_member(db, room, user_id) is not None


async def close_idle_room(db: AsyncSession, room_id: UUID) -> None:
    room = await queries.lock_room(db, room_id)
    if room is None or room.status is not RoomStatus.OPEN:
        return
    limit = MAX_REPLAY_WAIT if await queries.has_played(db, room) else MAX_ROOM_IDLE
    if room.updated_at < datetime.now(UTC) - limit:
        await queries.close_room(db, room)
        await db.flush()
        await queries.announce(db, room)


async def get_room(db: AsyncSession, room_id: UUID, user_id: int) -> GameRoom:
    """Return a room to one of its members. To others it does not exist."""
    room = await db.get(GameRoom, room_id)
    member = await queries.get_membership(db, room, user_id) if room else None
    if member and member.removed_at:
        raise RoomError(RoomErrorCode.REMOVED)
    if room is None or member is None or member.left_at is not None:
        raise RoomError(RoomErrorCode.NOT_FOUND)
    return room


async def leave_room(db: AsyncSession, room_id: UUID, user_id: int) -> None:
    """Leave the room and any game in it. The owner's role passes on.

    An empty room closes, and so does one whose game is over if nobody is left to play with.
    """
    room = await queries.lock_room(db, room_id)
    member = await _find_member(db, room, user_id) if room else None
    if room is None or member is None:
        raise RoomError(RoomErrorCode.NOT_FOUND)
    await forfeit(db, room, user_id)
    await _give_up_seat(db, room, member)


async def remove_player(db: AsyncSession, room_id: UUID, owner_id: int, user_id: int) -> None:
    """Let the owner of a private or group room send someone away, while no game is on.

    The player cannot come back to this room.
    """
    room = await queries.lock_room(db, room_id)
    if room is None or await _find_member(db, room, owner_id) is None:
        raise RoomError(RoomErrorCode.NOT_FOUND)
    if room.mode is RoomMode.QUICK or room.owner_id != owner_id:
        raise RoomError(RoomErrorCode.NOT_OWNER)
    if room.status is not RoomStatus.OPEN:
        raise RoomError(
            RoomErrorCode.PLAYING if room.status is RoomStatus.PLAYING else RoomErrorCode.CLOSED
        )
    member = await _find_member(db, room, user_id) if user_id != owner_id else None
    if member is None:
        raise RoomError(RoomErrorCode.PLAYER_NOT_FOUND)
    member.removed_at = func.now()
    await _give_up_seat(db, room, member)


async def _give_up_seat(db: AsyncSession, room: GameRoom, member: GamePlayer) -> None:
    """Free the member's seat. The room must be locked."""
    user_id = member.user_id
    member.left_at = func.now()
    await db.flush()
    remaining = await queries.get_members(db, room)
    is_too_small = len(remaining) < MIN_PLAYERS and await queries.has_played(db, room)
    if not remaining or is_too_small:
        await queries.close_room(db, room)
    if remaining and room.owner_id == user_id:
        room.owner_id = remaining[0][1].id
    _plan_start(room, len(remaining))
    await db.flush()
    await queries.announce(db, room)


async def vote_to_remove(
    db: AsyncSession, game_id: UUID, voter_id: int, target_id: int
) -> UUID | None:
    """Vote to send away the current player, who has missed a turn and is missing another.

    When more than half of the others agree, the player leaves the room, as after missing turns.
    Return the room they left, if so.
    """
    state, room = await lock_game(db, game_id)
    check_access(state, voter_id)
    count = await count_removal_votes(db, state)
    if count is None or count.target != target_id or target_id == voter_id:
        raise RoomError(RoomErrorCode.PLAYER_STILL_PLAYING)
    vote = insert(RemovalVote).values(
        game_id=game_id, target_id=target_id, voter_id=voter_id, last_action=count.last_action
    )
    await db.execute(
        vote.on_conflict_do_update(
            index_elements=["game_id", "target_id", "voter_id"],
            set_={"last_action": count.last_action, "created_at": func.now()},
        )
    )
    if len(count.voters | {voter_id}) >= count.needed:
        await leave_room(db, room.id, target_id)
        return room.id
    await db.flush()
    await queries.announce(db, room)
    return None


async def end_turn(db: AsyncSession, game_id: UUID) -> None:
    """Do what is due when a turn's time is up. Someone who keeps missing turns has to leave."""
    absent = await expire_turn(db, game_id)
    if absent is not None:
        game = await db.get_one(Game, game_id)
        await leave_room(db, game.room_id, absent)


async def remove_absent(db: AsyncSession, room_id: UUID, user_id: int) -> None:
    """Free the seat of someone who closed the app while waiting in a quick room."""
    room = await queries.lock_room(db, room_id)
    member = await _find_member(db, room, user_id) if room else None
    if (
        room
        and member
        and room.status is RoomStatus.OPEN
        and member.last_seen_at < datetime.now(UTC) - MAX_ABSENCE
    ):
        await leave_room(db, room_id, user_id)


def _plan_start(room: GameRoom, player_count: int) -> None:
    """Set when a quick game starts: at once if the room is full, else after a short wait."""
    if room.mode is not RoomMode.QUICK or room.status is not RoomStatus.OPEN:
        return
    now = datetime.now(UTC)
    if player_count < MIN_PLAYERS:
        room.starts_at = None
    elif player_count >= room.max_players:
        room.starts_at = now
    elif room.starts_at is None:
        room.starts_at = now + QUICK_START_DELAY


async def _find_member(db: AsyncSession, room: GameRoom, user_id: int) -> GamePlayer | None:
    """The user's membership, unless they left."""
    member = await queries.get_membership(db, room, user_id)
    return member if member and member.left_at is None else None


async def _describe_or_create(
    db: AsyncSession, existing: GameRoom | None, new_room: GameRoom
) -> RoomInfo:
    if existing:
        taken = await queries.get_taken_seats(db, existing)
        return RoomInfo(existing, await queries.get_code(db, existing), len(taken))
    db.add(new_room)
    await db.flush()
    code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LENGTH))
    db.add(RoomInvitation(room_id=new_room.id, code=code))
    db.add(GamePlayer(room_id=new_room.id, user_id=new_room.owner_id, seat=0))
    await db.flush()
    return RoomInfo(new_room, code, 1)
