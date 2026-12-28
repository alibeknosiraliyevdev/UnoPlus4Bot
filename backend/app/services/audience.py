"""Who has pressed Start in the bot and who has only opened the Mini App, for the admin."""

from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from app.models import User

SHOWN_PEOPLE = 100


@dataclass(frozen=True)
class Group:
    count: int
    newest: Sequence[User]
    """At most SHOWN_PEOPLE of them, the last to come first."""


@dataclass(frozen=True)
class Audience:
    started: Group
    only_app: Group
    """The bot cannot write to them."""
    others: Group
    """Wrote only in a group, or came before this was recorded and have not come back."""


async def _find(db: AsyncSession, condition: ColumnElement[bool], limit: int) -> Group:
    newest = select(User).where(condition).order_by(User.id.desc()).limit(limit)
    count = select(func.count()).select_from(User).where(condition)
    return Group(await db.scalar(count) or 0, (await db.scalars(newest)).all())


async def get_audience(db: AsyncSession, limit: int = SHOWN_PEOPLE) -> Audience:
    started = User.started_bot.is_(True)
    not_started = User.started_bot.is_(False)
    unknown = User.started_bot.is_(None)
    return Audience(
        started=await _find(db, started, limit),
        only_app=await _find(db, not_started & User.opened_app, limit),
        others=await _find(db, or_(unknown, not_started & ~User.opened_app), limit),
    )
