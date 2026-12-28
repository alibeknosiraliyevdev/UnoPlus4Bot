"""Who has pressed Start in the bot and who has only opened the Mini App, for the admin."""

from collections.abc import Sequence
from enum import StrEnum

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from app.models import User

PAGE_SIZE = 50


class AudienceGroup(StrEnum):
    STARTED = "started"
    # The bot cannot write to them.
    ONLY_APP = "only_app"
    # Wrote only in a group, or came before this was recorded and have not come back.
    OTHERS = "others"


def _condition(group: AudienceGroup) -> ColumnElement[bool]:
    not_started = User.started_bot.is_(False)
    match group:
        case AudienceGroup.STARTED:
            return User.started_bot.is_(True)
        case AudienceGroup.ONLY_APP:
            return not_started & User.opened_app
        case AudienceGroup.OTHERS:
            return or_(User.started_bot.is_(None), not_started & ~User.opened_app)


async def count_audience(db: AsyncSession) -> dict[AudienceGroup, int]:
    counts = [func.count().filter(_condition(group)) for group in AudienceGroup]
    row = (await db.execute(select(*counts).select_from(User))).one()
    return dict(zip(AudienceGroup, row, strict=True))


async def list_audience(
    db: AsyncSession, group: AudienceGroup, before: int | None = None, limit: int = PAGE_SIZE
) -> Sequence[User]:
    """The last to come first. `before` is the ID of the last user on the previous page."""
    query = select(User).where(_condition(group)).order_by(User.id.desc()).limit(limit)
    if before is not None:
        query = query.where(User.id < before)
    return (await db.scalars(query)).all()
