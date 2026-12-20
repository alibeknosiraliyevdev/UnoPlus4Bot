"""Queries for rooms, members and invitations."""

from collections.abc import Sequence
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import (
    Game,
    GamePlayer,
    GameRoom,
    GameStatus,
    RoomInvitation,
    RoomMode,
    RoomStatus,
    User,
)


async def lock_user(db: AsyncSession, user_id: int) -> None:
    """Make other transactions that lock this user wait."""
    await db.execute(select(User.id).where(User.id == user_id).with_for_update())


async def lock_chat(db: AsyncSession, chat_id: int) -> None:
    """Make other transactions that lock this chat wait. Chats have no row to lock."""
    await db.execute(select(func.pg_advisory_xact_lock(chat_id)))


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
