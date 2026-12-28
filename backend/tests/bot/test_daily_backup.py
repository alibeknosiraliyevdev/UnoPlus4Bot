from datetime import UTC, datetime

import pytest
from aiogram import Bot
from aiogram.types import BufferedInputFile
from conftest import FakeTelegram
from sqlalchemy import URL

from app.bot import texts
from app.bot.services import daily_backup
from app.bot.services.daily_backup import send_daily_backup, usable_password
from app.database import Sessions
from app.services.backup import decrypt

ADMIN = 99
PASSWORD = "a long test password"
# 09:30 and 08:30 in Tashkent.
MORNING = datetime(2026, 12, 29, 4, 30, tzinfo=UTC)
TOO_EARLY = datetime(2026, 12, 29, 3, 30, tzinfo=UTC)


async def test_the_admin_gets_a_backup_once_a_day(
    bot: Bot, telegram: FakeTelegram, sessions: Sessions, database_url: URL
) -> None:
    assert not await send_daily_backup(bot, sessions, database_url, ADMIN, PASSWORD, TOO_EARLY)
    assert telegram.documents == []

    for hour in (4, 10):
        now = MORNING.replace(hour=hour)
        assert await send_daily_backup(bot, sessions, database_url, ADMIN, PASSWORD, now)

    [document] = telegram.documents
    assert document.chat_id == ADMIN
    assert document.caption and document.caption.startswith("Bazaning nusxasi, 29.12.2026\n")
    file = document.document
    assert isinstance(file, BufferedInputFile)
    assert file.filename == "uno-2026-12-29.backup"
    assert decrypt(file.data, PASSWORD).contents.count("users") == 0


async def test_the_admin_hears_when_the_backup_is_too_large(
    bot: Bot,
    telegram: FakeTelegram,
    sessions: Sessions,
    database_url: URL,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(daily_backup, "MAX_FILE_SIZE", 100)

    assert await send_daily_backup(bot, sessions, database_url, ADMIN, PASSWORD, MORNING)

    assert telegram.documents == []
    assert [message.text for message in telegram.sent] == [texts.BACKUP_TOO_LARGE]


async def test_a_backup_that_failed_is_sent_later(
    bot: Bot, telegram: FakeTelegram, sessions: Sessions, database_url: URL
) -> None:
    away = database_url.set(port=1)
    with pytest.raises(OSError):
        await send_daily_backup(bot, sessions, away, ADMIN, PASSWORD, MORNING)

    assert await send_daily_backup(bot, sessions, database_url, ADMIN, PASSWORD, MORNING)
    assert len(telegram.documents) == 1


@pytest.mark.parametrize(
    ("value", "password", "logged"),
    [
        (f" {PASSWORD}\n", PASSWORD, "Daily backups are on"),
        ("qisqa", None, "needs 12 characters"),
        ("", None, "is not set"),
    ],
)
def test_the_log_tells_whether_there_are_backups(
    caplog: pytest.LogCaptureFixture, value: str, password: str | None, logged: str
) -> None:
    caplog.set_level("INFO")

    assert usable_password(value) == password

    assert logged in caplog.text
    assert value.strip() == "" or value.strip() not in caplog.text
