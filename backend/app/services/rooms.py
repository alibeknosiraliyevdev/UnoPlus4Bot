"""Creating, joining and leaving rooms."""

import secrets
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy import func
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import GamePlayer, GameRoom, RoomInvitation, RoomMode, RoomStatus
from app.repositories import rooms as queries
from app.services.errors import RoomError, RoomErrorCode
from app.services.games import forfeit

# No 0, 1, I or O, which are easily confused when someone types the code.
CODE_ALPHABET = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
CODE_LENGTH = 8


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


async def join_room(db: AsyncSession, user_id: int, code: str) -> JoinedRoom:
    found = await find_room(db, code)
    # The lock makes simultaneous joins take turns, so a room cannot overfill.
    room = await queries.lock_room(db, found.id)
    if room is None:
        raise RoomError(RoomErrorCode.NOT_FOUND)
    if room.status is RoomStatus.CLOSED:
        raise RoomError(RoomErrorCode.CLOSED)
    taken = await queries.get_taken_seats(db, room)
    invitation_code = await queries.get_code(db, room)
    member = await queries.get_membership(db, room, user_id)
    if member and member.left_at is None:
        return JoinedRoom(room, invitation_code, len(taken), is_new=False)
    if room.status is RoomStatus.PLAYING:
        raise RoomError(RoomErrorCode.PLAYING)
    if len(taken) >= room.max_players:
        raise RoomError(RoomErrorCode.FULL)

    seat = min(set(range(room.max_players)) - set(taken))
    if member:
        member.seat, member.left_at, member.joined_at = seat, None, func.now()
    else:
        db.add(GamePlayer(room_id=room.id, user_id=user_id, seat=seat))
    await db.flush()
    return JoinedRoom(room, invitation_code, len(taken) + 1, is_new=True)


async def find_room(db: AsyncSession, code: str) -> GameRoom:
    room = await queries.find_room_by_code(db, code.strip().upper())
    if room is None:
        raise RoomError(RoomErrorCode.NOT_FOUND)
    return room


async def get_room(db: AsyncSession, room_id: UUID, user_id: int) -> GameRoom:
    """Return a room to one of its members. To others it does not exist."""
    room = await db.get(GameRoom, room_id)
    if room is None or await _find_member(db, room, user_id) is None:
        raise RoomError(RoomErrorCode.NOT_FOUND)
    return room


async def leave_room(db: AsyncSession, room_id: UUID, user_id: int) -> None:
    """Leave the room and any game in it. The owner's role passes on; an empty room closes."""
    room = await queries.lock_room(db, room_id)
    member = await _find_member(db, room, user_id) if room else None
    if room is None or member is None:
        raise RoomError(RoomErrorCode.NOT_FOUND)
    await forfeit(db, room, user_id)
    member.left_at = func.now()
    await db.flush()
    remaining = await queries.get_members(db, room)
    if not remaining:
        room.status = RoomStatus.CLOSED
    elif room.owner_id == user_id:
        room.owner_id = remaining[0][1].id
    await db.flush()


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
