"""Queries for rooms, members and invitations."""

from collections.abc import Sequence
from datetime import datetime
from uuid import UUID

from sqlalchemy import delete, exists, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Game,
    GamePlayer,
    GameRoom,
    GameStatus,
    RoomInvitation,
    RoomMessage,
    RoomMode,
    RoomStatus,
    User,
)

# PostgreSQL carries the IDs of changed rooms to every API process on this channel.
CHANGES_CHANNEL = "room_changes"
# A number no Telegram chat has, so that it can share the lock space with `lock_chat`.
_QUICK_PLAY_LOCK = 0


async def announce(db: AsyncSession, room: GameRoom) -> None:
    """Tell the connected players that their room or game changed, once this is committed."""
    await db.execute(update(GameRoom).where(GameRoom.id == room.id).values(updated_at=func.now()))
    await db.execute(select(func.pg_notify(CHANGES_CHANNEL, str(room.id))))


async def close_room(db: AsyncSession, room: GameRoom) -> None:
    """Close the room. What the players wrote while waiting in it is not kept."""
    room.status = RoomStatus.CLOSED
    await db.execute(delete(RoomMessage).where(RoomMessage.room_id == room.id))


async def lock_user(db: AsyncSession, user_id: int) -> None:
    """Make other transactions that lock this user wait."""
    await db.execute(select(User.id).where(User.id == user_id).with_for_update())


async def lock_chat(db: AsyncSession, chat_id: int) -> None:
    """Make other transactions that lock this chat wait. Chats have no row to lock."""
    await db.execute(select(func.pg_advisory_xact_lock(chat_id)))


async def lock_quick_play(db: AsyncSession) -> None:
    """Make people who press "quick play" take turns, so that they meet in one room."""
    await db.execute(select(func.pg_advisory_xact_lock(_QUICK_PLAY_LOCK)))


async def find_open_private_room(db: AsyncSession, owner_id: int) -> GameRoom | None:
    query = select(GameRoom).where(
        GameRoom.owner_id == owner_id,
        GameRoom.mode == RoomMode.PRIVATE,
        GameRoom.status == RoomStatus.OPEN,
    )
    return (await db.scalars(query.order_by(GameRoom.created_at.desc()).limit(1))).first()


async def find_active_group_room(db: AsyncSession, chat_id: int) -> GameRoom | None:
    query = select(GameRoom).where(
        GameRoom.telegram_chat_id == chat_id, GameRoom.status != RoomStatus.CLOSED
    )
    return (await db.scalars(query.order_by(GameRoom.created_at.desc()).limit(1))).first()


async def find_own_quick_room(db: AsyncSession, user_id: int) -> GameRoom | None:
    """Lock and return the quick room the user is already in."""
    query = (
        select(GameRoom)
        .join(GamePlayer, GamePlayer.room_id == GameRoom.id)
        .where(
            GamePlayer.user_id == user_id,
            GamePlayer.left_at.is_(None),
            GameRoom.mode == RoomMode.QUICK,
            GameRoom.status != RoomStatus.CLOSED,
        )
        .limit(1)
        .with_for_update(of=GameRoom)
    )
    return (await db.scalars(query)).first()


async def find_waiting_quick_room(db: AsyncSession) -> GameRoom | None:
    """Lock and return the oldest quick room with a free seat."""
    taken = (
        select(func.count())
        .where(GamePlayer.room_id == GameRoom.id, GamePlayer.left_at.is_(None))
        .scalar_subquery()
    )
    query = (
        select(GameRoom)
        .where(
            GameRoom.mode == RoomMode.QUICK,
            GameRoom.status == RoomStatus.OPEN,
            taken < GameRoom.max_players,
        )
        .order_by(GameRoom.created_at)
        .limit(1)
        .with_for_update(of=GameRoom)
    )
    return (await db.scalars(query)).first()


async def find_due_quick_rooms(db: AsyncSession, now: datetime) -> Sequence[UUID]:
    query = select(GameRoom.id).where(GameRoom.status == RoomStatus.OPEN, GameRoom.starts_at <= now)
    return (await db.scalars(query)).all()


async def find_absent_players(db: AsyncSession, unseen_since: datetime) -> Sequence[GamePlayer]:
    """Players who closed the app while waiting in a quick room."""
    query = (
        select(GamePlayer)
        .join(GameRoom, GameRoom.id == GamePlayer.room_id)
        .where(
            GameRoom.mode == RoomMode.QUICK,
            GameRoom.status == RoomStatus.OPEN,
            GamePlayer.left_at.is_(None),
            GamePlayer.last_seen_at < unseen_since,
        )
    )
    return (await db.scalars(query)).all()


async def find_idle_rooms(
    db: AsyncSession, unplayed_since: datetime, played_since: datetime
) -> Sequence[UUID]:
    """Open rooms unchanged since then. Rooms that had a game have a time of their own."""
    has_played = exists().where(Game.room_id == GameRoom.id)
    query = select(GameRoom.id).where(
        GameRoom.status == RoomStatus.OPEN,
        (GameRoom.updated_at < unplayed_since) | (GameRoom.updated_at < played_since) & has_played,
    )
    return (await db.scalars(query)).all()


async def has_played(db: AsyncSession, room: GameRoom) -> bool:
    """Whether the room has had a game."""
    return bool(await db.scalar(select(exists().where(Game.room_id == room.id))))


async def move_group_rooms(db: AsyncSession, old_chat_id: int, new_chat_id: int) -> None:
    await db.execute(
        update(GameRoom)
        .where(GameRoom.telegram_chat_id == old_chat_id)
        .values(telegram_chat_id=new_chat_id)
    )


async def mark_seen(db: AsyncSession, room: GameRoom, user_id: int) -> None:
    await db.execute(
        update(GamePlayer)
        .where(GamePlayer.room_id == room.id, GamePlayer.user_id == user_id)
        .values(last_seen_at=func.now())
    )


async def get_code(db: AsyncSession, room: GameRoom) -> str:
    query = select(RoomInvitation.code).where(RoomInvitation.room_id == room.id)
    return (await db.scalars(query.order_by(RoomInvitation.created_at).limit(1))).one()


async def lock_room(db: AsyncSession, room_id: UUID) -> GameRoom | None:
    """Every change to a room or its game takes this lock first, so changes happen one by one."""
    query = select(GameRoom).where(GameRoom.id == room_id).with_for_update()
    return (await db.scalars(query.execution_options(populate_existing=True))).one_or_none()


async def find_room_by_code(db: AsyncSession, code: str) -> GameRoom | None:
    query = (
        select(GameRoom)
        .join(RoomInvitation, RoomInvitation.room_id == GameRoom.id)
        .where(
            RoomInvitation.code == code,
            RoomInvitation.expires_at.is_(None) | (RoomInvitation.expires_at > func.now()),
        )
    )
    return (await db.scalars(query)).one_or_none()


async def get_membership(db: AsyncSession, room: GameRoom, user_id: int) -> GamePlayer | None:
    return await db.get(GamePlayer, (room.id, user_id))


async def get_taken_seats(db: AsyncSession, room: GameRoom) -> Sequence[int]:
    query = select(GamePlayer.seat).where(
        GamePlayer.room_id == room.id, GamePlayer.left_at.is_(None)
    )
    return (await db.scalars(query)).all()


async def get_members(db: AsyncSession, room: GameRoom) -> Sequence[tuple[GamePlayer, User]]:
    """The people in the room now, by seat."""
    query = (
        select(GamePlayer, User)
        .join(User, User.id == GamePlayer.user_id)
        .where(GamePlayer.room_id == room.id, GamePlayer.left_at.is_(None))
        .order_by(GamePlayer.seat)
    )
    return [(member, user) for member, user in await db.execute(query)]


async def find_active_game(db: AsyncSession, room: GameRoom) -> Game | None:
    query = select(Game).where(Game.room_id == room.id, Game.status == GameStatus.ACTIVE)
    return (await db.scalars(query.execution_options(populate_existing=True))).one_or_none()


async def find_expired_games(db: AsyncSession, now: datetime) -> Sequence[UUID]:
    """Games in which the current player ran out of time."""
    query = select(Game.id).where(Game.status == GameStatus.ACTIVE, Game.decision_deadline <= now)
    return (await db.scalars(query)).all()


async def get_user_rooms(db: AsyncSession, user_id: int, limit: int = 10) -> Sequence[GameRoom]:
    """Rooms the user is in, most recently joined first."""
    query = (
        select(GameRoom)
        .join(GamePlayer, GamePlayer.room_id == GameRoom.id)
        .where(
            GamePlayer.user_id == user_id,
            GamePlayer.left_at.is_(None),
            GameRoom.status != RoomStatus.CLOSED,
        )
        .order_by(GamePlayer.joined_at.desc(), GameRoom.id)
        .limit(limit)
    )
    return (await db.scalars(query)).all()
