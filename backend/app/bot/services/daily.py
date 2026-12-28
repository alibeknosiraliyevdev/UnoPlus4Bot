"""Things the bot does once a day, in the morning."""

import asyncio
import logging
from collections.abc import Awaitable, Callable
from datetime import UTC, date, datetime, time
from typing import Never

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import Sessions
from app.models import DailyBackup, DailyReport
from app.services.activity import UZBEK_TIME

logger = logging.getLogger(__name__)

MORNING = time(9, 0)
"""In Uzbek time."""
CHECK_SECONDS = 60


async def do_once_a_day(
    sessions: Sessions,
    done: type[DailyReport] | type[DailyBackup],
    now: datetime,
    job: Callable[[AsyncSession, date], Awaitable[None]],
) -> bool:
    """Do the job from MORNING on, unless `done` has a row for the day. False while it is too early.

    If the process was down at that time, the job is done when it is back, and only once when
    several processes run the bot.
    """
    local = now.astimezone(UZBEK_TIME)
    if local.time() < MORNING:
        return False
    async with sessions.begin() as db:
        claim = insert(done).values(day=local.date()).on_conflict_do_nothing()
        if (await db.execute(claim.returning(done.day))).first() is not None:
            # Within the transaction: if the job fails, the next try does it.
            await job(db, local.date())
    return True


async def repeat_every_day(name: str, attempt: Callable[[datetime], Awaitable[bool]]) -> Never:
    """Try again every minute until it is done for the day."""
    done: date | None = None
    while True:
        now = datetime.now(UTC)
        today = now.astimezone(UZBEK_TIME).date()
        if done != today:
            try:
                if await attempt(now):
                    done = today
            except Exception as error:
                # Most likely the database or Telegram is away for a moment.
                logger.warning("Could not send the %s: %s", name, type(error).__name__)
        await asyncio.sleep(CHECK_SECONDS)
