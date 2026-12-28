"""An encrypted copy of the database for the admin, every morning."""

import asyncio
import logging
from datetime import date, datetime
from typing import Never

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.types import BufferedInputFile
from sqlalchemy import URL
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot import texts
from app.bot.services.daily import do_once_a_day, repeat_every_day
from app.database import Sessions
from app.models import DailyBackup
from app.services.backup import MIN_PASSWORD_LENGTH, create_backup, encrypt

logger = logging.getLogger(__name__)

# Telegram takes files of up to 50 MB from bots.
MAX_FILE_SIZE = 49 * 1024 * 1024
UPLOAD_SECONDS = 300


def usable_password(value: str) -> str | None:
    """The password from the settings, or None for no backups. The log tells which it is."""
    password = value.strip()
    if len(password) >= MIN_PASSWORD_LENGTH:
        logger.info("Daily backups are on")
        return password
    if password:
        logger.error("No backups: BACKUP_PASSWORD needs %d characters or more", MIN_PASSWORD_LENGTH)
    else:
        logger.warning("No backups: BACKUP_PASSWORD is not set")
    return None


async def send_daily_backup(
    bot: Bot, sessions: Sessions, url: URL, admin_id: int, password: str, now: datetime
) -> bool:
    """Send the backup, once a day. False while it is too early."""

    async def send(_: AsyncSession, today: date) -> None:
        backup = await create_backup(url)
        file = await asyncio.to_thread(encrypt, backup.archive, password)
        try:
            if len(file) > MAX_FILE_SIZE:
                logger.error("The backup is too large for Telegram: %d bytes", len(file))
                await bot.send_message(admin_id, texts.BACKUP_TOO_LARGE)
                return
            await bot.send_document(
                admin_id,
                BufferedInputFile(file, f"uno-{today}.backup"),
                caption=texts.backup(today, backup.contents),
                request_timeout=UPLOAD_SECONDS,
            )
            logger.info("Backup sent to the admin: %d bytes", len(file))
        except (TelegramForbiddenError, TelegramBadRequest):
            logger.error("The backup did not reach the admin. Has the admin pressed Start?")

    return await do_once_a_day(sessions, DailyBackup, now, send)


async def run_daily_backups(
    bot: Bot, sessions: Sessions, url: URL, admin_id: int, password: str
) -> Never:
    await repeat_every_day(
        "backup", lambda now: send_daily_backup(bot, sessions, url, admin_id, password, now)
    )
