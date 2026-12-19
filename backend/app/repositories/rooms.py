"""Queries for rooms, members and invitations."""

from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import GamePlayer, GameRoom, RoomInvitation, RoomMode, RoomStatus, User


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


async def lock_room_by_code(db: AsyncSession, code: str) -> GameRoom | None:
    query = (
        select(GameRoom)
        .join(RoomInvitation, RoomInvitation.room_id == GameRoom.id)
        .where(
            RoomInvitation.code == code,
            RoomInvitation.expires_at.is_(None) | (RoomInvitation.expires_at > func.now()),
        )
        .with_for_update(of=GameRoom)
    )
    return (await db.scalars(query)).one_or_none()


async def get_membership(db: AsyncSession, room: GameRoom, user_id: int) -> GamePlayer | None:
    return await db.get(GamePlayer, (room.id, user_id))


async def get_taken_seats(db: AsyncSession, room: GameRoom) -> Sequence[int]:
    query = select(GamePlayer.seat).where(
        GamePlayer.room_id == room.id, GamePlayer.left_at.is_(None)
    )
    return (await db.scalars(query)).all()
