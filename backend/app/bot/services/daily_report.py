"""Yesterday's numbers for the admin, every morning."""

import asyncio
import logging
from datetime import UTC, date, datetime, time, timedelta
from typing import Never

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from sqlalchemy.dialects.postgresql import insert

from app.bot import texts
from app.database import Sessions
from app.models import DailyReport
from app.services.activity import UZBEK_TIME, get_report

logger = logging.getLogger(__name__)

REPORT_TIME = time(9, 0)
"""In Uzbek time."""
CHECK_SECONDS = 60


async def send_daily_report(bot: Bot, sessions: Sessions, admin_id: int, now: datetime) -> bool:
    """Send the report of the day before, once a day, from REPORT_TIME on.

    False while it is too early. If the process was down at that time, the report comes when it
    is back, and only one goes out when several processes run the bot.
    """
    local = now.astimezone(UZBEK_TIME)
    if local.time() < REPORT_TIME:
        return False
    async with sessions.begin() as db:
        claim = insert(DailyReport).values(day=local.date()).on_conflict_do_nothing()
        if (await db.execute(claim.returning(DailyReport.day))).first() is None:
            return True
        report = await get_report(db, last=local.date() - timedelta(days=1))
        try:
            # Within the transaction: if Telegram is away, the next try sends it.
            await bot.send_message(admin_id, texts.activity_report(report, daily=True))
        except (TelegramForbiddenError, TelegramBadRequest):
            logger.warning("The daily report did not reach the admin. Has the admin pressed Start?")
    return True


async def run_daily_reports(bot: Bot, sessions: Sessions, admin_id: int) -> Never:
    done: date | None = None
    while True:
        now = datetime.now(UTC)
        today = now.astimezone(UZBEK_TIME).date()
        if done != today:
            try:
                if await send_daily_report(bot, sessions, admin_id, now):
                    done = today
            except Exception as error:
                # Most likely the database or Telegram is away for a moment.
                logger.warning("Could not send the daily report: %s", type(error).__name__)
        await asyncio.sleep(CHECK_SECONDS)
