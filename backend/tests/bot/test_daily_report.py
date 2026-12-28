from datetime import UTC, date, datetime

import pytest
from aiogram import Bot
from aiogram.exceptions import TelegramNetworkError
from aiogram.methods import SendMessage
from aiogram.types import InlineKeyboardMarkup
from conftest import FakeTelegram
from services.test_users import register
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot.services.daily_report import send_daily_report
from app.database import Sessions
from app.models import DailyReport, UserActivity

ADMIN = 99
# 09:30 and 08:30 on the 22nd in Tashkent.
MORNING = datetime(2026, 12, 22, 4, 30, tzinfo=UTC)
TOO_EARLY = datetime(2026, 12, 22, 3, 30, tzinfo=UTC)


async def test_the_admin_gets_yesterday_once_a_day(
    bot: Bot, telegram: FakeTelegram, sessions: Sessions, db: AsyncSession
) -> None:
    ali = await register(db, 1)
    db.add_all(
        [
            UserActivity(user_id=ali.id, day=date(2026, 12, 21)),
            UserActivity(user_id=ali.id, day=date(2026, 12, 22)),  # today is not in it
        ]
    )
    await db.commit()

    assert not await send_daily_report(bot, sessions, ADMIN, TOO_EARLY)
    assert telegram.sent == []

    assert await send_daily_report(bot, sessions, ADMIN, MORNING)
    [message] = telegram.sent
    assert message.chat_id == ADMIN
    assert isinstance(message.text, str)
    lines = message.text.splitlines()
    assert lines[0] == "Kunlik hisobot, O'zbekiston vaqti bilan"
    assert lines[2] == "Kecha, 21.12: faol 1, yangi 0, o'yin 0"
    assert lines[3].startswith("20.12: ")

    assert await send_daily_report(bot, sessions, ADMIN, MORNING.replace(hour=15))
    assert len(telegram.sent) == 1


async def test_the_report_has_a_button_to_the_mini_app(
    bot: Bot, telegram: FakeTelegram, sessions: Sessions
) -> None:
    await send_daily_report(bot, sessions, ADMIN, MORNING, "https://uno.example")

    [message] = telegram.sent
    assert message.text == (
        "Kunlik hisobot, kecha (21.12)\n\nFaol odamlar: 0\nYangi odamlar: 0\nO'yinlar: 0"
    )
    assert isinstance(message.reply_markup, InlineKeyboardMarkup)


async def test_a_report_that_could_not_go_out_is_sent_later(
    bot: Bot,
    telegram: FakeTelegram,
    sessions: Sessions,
    db: AsyncSession,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def offline(*_: object, **__: object) -> None:
        raise TelegramNetworkError(SendMessage(chat_id=ADMIN, text=""), "timeout")

    with monkeypatch.context() as patch:
        patch.setattr(bot, "send_message", offline)
        with pytest.raises(TelegramNetworkError):
            await send_daily_report(bot, sessions, ADMIN, MORNING)
    assert await db.scalar(select(func.count()).select_from(DailyReport)) == 0

    assert await send_daily_report(bot, sessions, ADMIN, MORNING)
    assert len(telegram.sent) == 1


async def test_an_admin_who_blocked_the_bot_is_not_asked_again(
    bot: Bot, telegram: FakeTelegram, sessions: Sessions, caplog: pytest.LogCaptureFixture
) -> None:
    telegram.blocked_by.add(ADMIN)

    assert await send_daily_report(bot, sessions, ADMIN, MORNING)
    assert "did not reach the admin" in caplog.text

    telegram.blocked_by.clear()
    assert await send_daily_report(bot, sessions, ADMIN, MORNING)
    assert telegram.sent == []
