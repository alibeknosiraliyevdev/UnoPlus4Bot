from typing import cast

import pytest
from aiogram import Bot
from aiogram.exceptions import TelegramForbiddenError, TelegramRetryAfter
from aiogram.methods import CopyMessage
from aiogram.types import InlineKeyboardMarkup, ReplyKeyboardMarkup
from conftest import FakeTelegram

from app.bot import main as bot_main
from app.bot import texts
from app.bot.main import create_dispatcher
from app.bot.services import broadcast
from app.database import Sessions
from app.repositories.users import save_user
from bot.test_handlers import ADMIN, ALI, VALI, Client


@pytest.fixture
def client(bot: Bot, telegram: FakeTelegram, sessions: Sessions) -> Client:
    return Client(bot, telegram, sessions)


async def test_the_admin_sees_who_was_active_today(client: Client) -> None:
    await client.send(ALI, "/start")
    await client.send(VALI, "/start")
    await client.send(ALI, "/profile")

    [(chat, report)] = await client.send(ADMIN, "/stats")

    assert chat == ADMIN
    assert ": faol 3, yangi 3, o'yin 0\n" in report
    assert report.splitlines()[2].startswith("Bugun, ")
    assert "7 kunda faol bo'lganlar: 3" in report
    assert "Jami foydalanuvchilar: 3" in report


async def test_the_admin_opens_the_statistics(
    bot: Bot, telegram: FakeTelegram, sessions: Sessions
) -> None:
    client = Client(bot, telegram, sessions)
    client.dispatcher = create_dispatcher(sessions, ADMIN, "https://uno.example")
    await client.send(ALI, "/start")

    [(_, text)] = await client.send(ADMIN, "/stats")

    assert text.startswith("Statistika, bugun (")
    assert text.endswith("Faol odamlar: 2\nYangi odamlar: 2\nO'yinlar: 0")
    markup = telegram.sent[-1].reply_markup
    assert isinstance(markup, InlineKeyboardMarkup)
    app = markup.inline_keyboard[0][0].web_app
    assert app and app.url == "https://uno.example/?screen=stats"


async def test_the_admin_opens_the_list_of_users(
    bot: Bot, telegram: FakeTelegram, sessions: Sessions
) -> None:
    client = Client(bot, telegram, sessions)
    async with sessions.begin() as db:
        for telegram_id in (VALI, 33):
            await save_user(
                db,
                telegram_id=telegram_id,
                first_name="Vali",
                last_name=None,
                username=None,
                opened_app=True,
            )
    await client.send(ALI, "/start")
    await client.send(33, "/start")  # was in the Mini App first
    await client.send(44, "/uno", group=True)

    assert await client.send(ADMIN, "/users") == [
        (ADMIN, "Botda Start bosganlar: 3\nFaqat Mini App'ga kirganlar: 1\nBoshqalar: 1")
    ]
    assert telegram.sent[-1].reply_markup is None  # this bot has no Mini App

    client.dispatcher = create_dispatcher(sessions, ADMIN, "https://uno.example/")
    await client.send(ADMIN, "/users")
    markup = telegram.sent[-1].reply_markup
    assert isinstance(markup, InlineKeyboardMarkup)
    app = markup.inline_keyboard[0][0].web_app
    assert app and app.url == "https://uno.example/?screen=users"


async def test_others_cannot_use_admin_commands(client: Client) -> None:
    assert await client.send(ALI, "/stats") == []
    assert await client.send(ALI, "/users") == []
    assert await client.send(ALI, "/broadcast") == []
    assert await client.send(ADMIN, "/stats", group=True) == []


async def test_the_admin_writes_to_everyone(client: Client, telegram: FakeTelegram) -> None:
    for user in (ALI, VALI, 33):
        await client.send(user, "/start")
    telegram.blocked_by.add(VALI)

    assert await client.send(ADMIN, "/broadcast") == [(ADMIN, texts.WRITE_BROADCAST)]
    # A photo or a sticker has no text; it is copied all the same.
    assert await client.send(ADMIN, None) == [(ADMIN, texts.confirm_broadcast(3))]
    markup = telegram.sent[-1].reply_markup
    assert isinstance(markup, ReplyKeyboardMarkup)
    assert [row[0].text for row in markup.keyboard] == [texts.SEND_BUTTON, texts.CANCEL_BUTTON]
    assert telegram.copied == []

    replies = await client.send(ADMIN, texts.SEND_BUTTON)

    assert replies == [(ADMIN, texts.BROADCAST_STARTED), (ADMIN, texts.broadcast_done(2, 1))]
    assert telegram.copied == [(ALI, ADMIN, 1), (33, ADMIN, 1)]
    assert client.menu_button() is None  # the result comes without a keyboard
    # It is over: the button sends nothing again.
    await client.send(ADMIN, texts.SEND_BUTTON)
    assert len(telegram.copied) == 2


async def test_the_admin_can_change_their_mind(client: Client, telegram: FakeTelegram) -> None:
    await client.send(ALI, "/start")

    await client.send(ADMIN, "/broadcast")
    assert await client.send(ADMIN, texts.CANCEL_BUTTON) == [(ADMIN, texts.COMPLAINT_CANCELLED)]
    assert await client.send(ADMIN, "salom") == []

    await client.send(ADMIN, "/broadcast")
    await client.send(ADMIN, "salom")
    [(_, report)] = await client.send(ADMIN, "/stats")
    assert report.startswith("Statistika")
    assert await client.send(ADMIN, texts.SEND_BUTTON) == []
    assert telegram.copied == []


async def test_nobody_to_write_to(client: Client) -> None:
    await client.send(ADMIN, "/broadcast")

    assert await client.send(ADMIN, "salom") == [(ADMIN, texts.NO_RECIPIENTS)]


async def test_sending_waits_when_telegram_asks(monkeypatch: pytest.MonkeyPatch) -> None:
    waits: list[float] = []
    method = CopyMessage(chat_id=1, from_chat_id=ADMIN, message_id=1)
    answers: list[Exception | None] = [
        TelegramRetryAfter(method, "Too Many Requests", retry_after=3),
        None,
        TelegramForbiddenError(method, "bot was blocked by the user"),
    ]

    class FakeBot:
        async def copy_message(self, **_: object) -> None:
            answer = answers.pop(0)
            if answer:
                raise answer

    async def fake_sleep(seconds: float) -> None:
        waits.append(seconds)

    monkeypatch.setattr(broadcast, "sleep", fake_sleep)

    delivery = await broadcast.send_to_everyone(cast(Bot, FakeBot()), [1, 2], ADMIN, 1)

    assert (delivery.sent, delivery.failed) == (1, 1)
    assert waits == [3, broadcast.SEND_INTERVAL, broadcast.SEND_INTERVAL]


async def test_the_admin_gets_their_own_menu(
    bot: Bot, telegram: FakeTelegram, caplog: pytest.LogCaptureFixture
) -> None:
    await bot_main.publish_commands(bot, ADMIN)

    assert telegram.commands == list(texts.COMMANDS)
    assert telegram.chat_commands == {ADMIN: [*texts.COMMANDS, *texts.ADMIN_COMMANDS]}

    telegram.unknown_chats.add(ADMIN)
    await bot_main.publish_commands(bot, ADMIN)
    assert "Has the admin pressed Start" in caplog.text
