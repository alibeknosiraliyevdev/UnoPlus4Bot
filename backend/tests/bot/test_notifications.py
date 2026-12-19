from aiogram import Bot
from conftest import FakeTelegram

from app.bot import texts
from app.bot.services.notifications import notify_game_finished, notify_game_started
from app.game_engine import PlayerResult


async def test_game_started_reaches_everyone_it_can(bot: Bot, telegram: FakeTelegram) -> None:
    telegram.blocked_by.add(2)

    await notify_game_started(bot, [1, 2, 3], "https://t.me/TestUnoBot?start=CODE")

    assert [(m.chat_id, m.text) for m in telegram.sent] == [
        (1, texts.GAME_STARTED),
        (3, texts.GAME_STARTED),
    ]


async def test_game_result(bot: Bot, telegram: FakeTelegram) -> None:
    standings = [("Ali", PlayerResult(1, 1, 45, 0)), ("Vali", PlayerResult(2, 2, 0, 45))]

    await notify_game_finished(bot, [7], standings)

    assert telegram.sent[0].text == ("O'yin tugadi! G'olib: Ali (+45 ochko)\n\n1. Ali\n2. Vali")
