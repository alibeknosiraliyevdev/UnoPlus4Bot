import pytest
from aiogram import Bot
from aiogram.types import InlineKeyboardMarkup
from conftest import FakeTelegram

from app.bot.handlers.mic_test import TEXT
from app.database import Sessions
from bot.test_handlers import ALI, Client


@pytest.mark.parametrize("address", ["https://uno.example", "https://uno.example/"])
async def test_opens_the_page_in_telegram(
    bot: Bot, telegram: FakeTelegram, sessions: Sessions, address: str
) -> None:
    client = Client(bot, telegram, sessions)
    client.dispatcher["web_app_url"] = address

    assert await client.send(ALI, "/mictest") == [(ALI, TEXT)]

    markup = telegram.sent[0].reply_markup
    assert isinstance(markup, InlineKeyboardMarkup)
    app = markup.inline_keyboard[0][0].web_app
    assert app and app.url == "https://uno.example/mic-test.html"
    assert await client.send(ALI, "/mictest", group=True) == []
