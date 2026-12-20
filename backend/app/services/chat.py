"""Messages and emoji that players send each other during a game."""

from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.game_engine import ErrorCode, GameRuleError
from app.models import GameMessage, GameStatus, User
from app.repositories.rooms import announce
from app.services.games import check_access, lock_game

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
    if (await db.scalar(recent) or 0) >= MAX_MESSAGES:
        raise TooManyMessagesError
    db.add(GameMessage(game_id=game_id, user_id=user_id, text=text))
    await db.flush()
    await announce(db, room)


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
