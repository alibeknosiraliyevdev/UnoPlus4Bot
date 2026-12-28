"""Who was active on which day, and the admin's report of it."""

from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone

from sqlalchemy import Date, cast, func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.sql.elements import ColumnElement

from app.models import Game, User, UserActivity

# Days are counted in Uzbek time. Uzbekistan has no summer time, so the offset never changes.
UZBEK_TIME = timezone(timedelta(hours=5))
_ZONE_NAME = "Asia/Tashkent"


def today() -> date:
    return datetime.now(UZBEK_TIME).date()


async def note_activity(db: AsyncSession, user_id: int) -> None:
    """Count the user as active today. Saved once a day, however often they come."""
    query = insert(UserActivity).values(user_id=user_id, day=today()).on_conflict_do_nothing()
    await db.execute(query)


@dataclass(frozen=True)
class DayCounts:
    day: date
    active: int
    new: int
    """Users who came for the first time."""
    games: int
    """Games started."""


@dataclass(frozen=True)
class ActivityReport:
    days: list[DayCounts]
    """Today first."""
    active: int
    """Different people active on any of these days."""
    active_since: date | None
    """The first day on which active people were counted."""
    users: int


def _local_day(moment: ColumnElement[datetime]) -> ColumnElement[date]:
    return cast(func.timezone(_ZONE_NAME, moment), Date)


async def _count_per_day(
    db: AsyncSession, day: ColumnElement[date], first: date, last: date
) -> dict[date, int]:
    query = select(day, func.count()).where(day.between(first, last)).group_by(day)
    return {row[0]: row[1] for row in await db.execute(query)}


async def get_report(db: AsyncSession, days: int = 7, last: date | None = None) -> ActivityReport:
    """The `days` days up to `last`, today unless given."""
    last = last or today()
    first = last - timedelta(days=days - 1)
    active = await _count_per_day(db, UserActivity.day.expression, first, last)
    new = await _count_per_day(db, _local_day(User.created_at.expression), first, last)
    games = await _count_per_day(db, _local_day(Game.started_at.expression), first, last)
    counts = [
        DayCounts(day, active.get(day, 0), new.get(day, 0), games.get(day, 0))
        for day in (last - timedelta(days=n) for n in range(days))
    ]
    everyone = select(func.count(func.distinct(UserActivity.user_id))).where(
        UserActivity.day.between(first, last)
    )
    return ActivityReport(
        days=counts,
        active=await db.scalar(everyone) or 0,
        active_since=await db.scalar(select(func.min(UserActivity.day))),
        users=await db.scalar(select(func.count()).select_from(User)) or 0,
    )
