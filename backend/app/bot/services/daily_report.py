"""Yesterday's numbers for the admin, every morning."""

import logging
from datetime import date, datetime, timedelta
from typing import Never

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot import texts
from app.bot.keyboards import admin as keyboards
from app.bot.services.daily import do_once_a_day, repeat_every_day
from app.database import Sessions
from app.models import DailyReport
from app.services.activity import get_report

logger = logging.getLogger(__name__)


async def send_daily_report(
    bot: Bot, sessions: Sessions, admin_id: int, now: datetime, web_app_url: str | None = None
) -> bool:
    """Send the report of the day before, once a day. False while it is too early."""

    async def send(db: AsyncSession, today: date) -> None:
        report = await get_report(db, last=today - timedelta(days=1))
        keyboard = keyboards.stats(web_app_url)
        text = texts.activity_report(report, daily=True, with_days=keyboard is None)
        try:
            await bot.send_message(admin_id, text, reply_markup=keyboard)
        except (TelegramForbiddenError, TelegramBadRequest):
            logger.warning("The daily report did not reach the admin. Has the admin pressed Start?")

    return await do_once_a_day(sessions, DailyReport, now, send)


async def run_daily_reports(
    bot: Bot, sessions: Sessions, admin_id: int, web_app_url: str | None
) -> Never:
    await repeat_every_day(
        "daily report", lambda now: send_daily_report(bot, sessions, admin_id, now, web_app_url)
    )
