"""Messages and emoji that players send each other while waiting in a room or playing."""

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.game_engine import ErrorCode, GameRuleError
from app.models import GameMessage, GameStatus, RoomMessage, RoomStatus, User
from app.repositories import rooms as queries
from app.repositories.rooms import announce
from app.services.errors import RoomError, RoomErrorCode
from app.services.games import check_access, lock_game
from app.services.rooms import get_room

MAX_MESSAGE_LENGTH = 200
# The players' apps receive only the newest messages.
SHOWN_MESSAGES = 30
# Keeps one person from flooding the others.
MAX_MESSAGES = 5
PERIOD = timedelta(seconds=10)


class TooManyMessagesError(Exception):
    """The player has to wait a little before writing again."""


async def send_message(db: AsyncSession, game_id: UUID, user_id: int, text: str) -> None:
    # The lock also makes the player's own simultaneous messages take turns.
    state, room = await lock_game(db, game_id)
    check_access(state, user_id)
    if state.game.status is not GameStatus.ACTIVE:
        raise GameRuleError(ErrorCode.GAME_FINISHED)
    recent = select(func.count()).where(
        GameMessage.game_id == game_id,
        GameMessage.user_id == user_id,
        GameMessage.created_at > datetime.now(UTC) - PERIOD,
    )
    await _check_pace(db, recent)
    db.add(GameMessage(game_id=game_id, user_id=user_id, text=text))
    await db.flush()
    await announce(db, room)


async def send_room_message(db: AsyncSession, room_id: UUID, user_id: int, text: str) -> None:
    """Write to the others while waiting for a game. During a game the game's chat is used."""
    room = await queries.lock_room(db, room_id)
    if room is None:
        raise RoomError(RoomErrorCode.NOT_FOUND)
    await get_room(db, room_id, user_id)  # only for members
    if room.status is RoomStatus.PLAYING:
        raise RoomError(RoomErrorCode.PLAYING)
    if room.status is RoomStatus.CLOSED:
        raise RoomError(RoomErrorCode.CLOSED)
    recent = select(func.count()).where(
        RoomMessage.room_id == room_id,
        RoomMessage.user_id == user_id,
        RoomMessage.created_at > datetime.now(UTC) - PERIOD,
    )
    await _check_pace(db, recent)
    db.add(RoomMessage(room_id=room_id, user_id=user_id, text=text))
    await db.flush()
    await announce(db, room)


async def _check_pace(db: AsyncSession, recent: Select[int]) -> None:
    count = await db.scalar(recent) or 0
    if count >= MAX_MESSAGES:
        raise TooManyMessagesError


async def get_messages(db: AsyncSession, game_id: UUID) -> Sequence[tuple[GameMessage, User]]:
    """The newest messages, oldest of them first."""
    query = (
        select(GameMessage, User)
        .join(User, User.id == GameMessage.user_id)
        .where(GameMessage.game_id == game_id)
        .order_by(GameMessage.id.desc())
        .limit(SHOWN_MESSAGES)
    )
    return [(message, user) for message, user in await db.execute(query)][::-1]


async def get_room_messages(db: AsyncSession, room_id: UUID) -> Sequence[tuple[RoomMessage, User]]:
    """The newest messages written while waiting in the room, oldest of them first."""
    query = (
        select(RoomMessage, User)
        .join(User, User.id == RoomMessage.user_id)
        .where(RoomMessage.room_id == room_id)
        .order_by(RoomMessage.id.desc())
        .limit(SHOWN_MESSAGES)
    )
    return [(message, user) for message, user in await db.execute(query)][::-1]
