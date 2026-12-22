import re
from datetime import UTC, datetime

import pytest
from aiogram import Bot, Dispatcher
from aiogram.types import Chat, InlineKeyboardMarkup, Message, ReplyKeyboardMarkup, Update, User
from conftest import FakeTelegram
from sqlalchemy import func, select, update

from app.bot import texts
from app.bot.main import create_dispatcher
from app.database import Sessions
from app.models import User as DbUser
from app.models import UserStatistics

GROUP = -1001234567890
ALI, VALI, ADMIN = 11, 22, 99


class Client:
    """Sends messages to the bot as Telegram users and collects the replies."""

    def __init__(self, bot: Bot, telegram: FakeTelegram, sessions: Sessions) -> None:
        self.bot, self.telegram = bot, telegram
        self.dispatcher: Dispatcher = create_dispatcher(sessions, ADMIN)

    async def send(
        self,
        sender: int,
        text: str | None,
        *,
        group: bool = False,
        is_bot: bool = False,
        with_rules: bool = False,
    ) -> list[tuple[object, str]]:
        """Return the (chat, text) pairs sent in response.

        The rules a newcomer gets are left out, unless `with_rules` is set.
        """
        self.telegram.sent.clear()
        message = Message(
            message_id=1,
            date=datetime.now(UTC),
            chat=Chat(id=GROUP, type="supergroup") if group else Chat(id=sender, type="private"),
            from_user=User(id=sender, is_bot=is_bot, first_name=f"User{sender}"),
            text=text,
        )
        await self.dispatcher.feed_update(self.bot, Update(update_id=1, message=message))
        replies = [(sent.chat_id, sent.text) for sent in self.telegram.sent]
        return [r for r in replies if with_rules or r[1] != texts.RULES]

    def menu_button(self) -> str | None:
        """The first button under the text field that the last message put there."""
        markup = self.telegram.sent[-1].reply_markup
        return markup.keyboard[0][0].text if isinstance(markup, ReplyKeyboardMarkup) else None

    def menu_buttons(self) -> list[str]:
        markup = self.telegram.sent[-1].reply_markup
        assert isinstance(markup, ReplyKeyboardMarkup)
        return [button.text for row in markup.keyboard for button in row]

    def button_url(self) -> str:
        markup = self.telegram.sent[0].reply_markup
        assert isinstance(markup, InlineKeyboardMarkup)
        url = markup.inline_keyboard[0][0].url
        assert url
        return url


@pytest.fixture
def client(bot: Bot, telegram: FakeTelegram, sessions: Sessions) -> Client:
    return Client(bot, telegram, sessions)


def find_code(text: str) -> str:
    match = re.search(r"Kodi: (\w+)", text)
    assert match
    return match[1]


async def count_users(sessions: Sessions) -> int:
    async with sessions() as db:
        return await db.scalar(select(func.count()).select_from(DbUser)) or 0


async def test_a_newcomer_gets_the_rules_once(client: Client) -> None:
    first = await client.send(ALI, "/start", with_rules=True)
    assert first == [(ALI, texts.START), (ALI, texts.RULES)]
    assert client.menu_buttons() == [texts.COMPLAINT_BUTTON, texts.RULES_BUTTON]

    assert await client.send(ALI, "/start", with_rules=True) == [(ALI, texts.START)]


async def test_a_guest_from_an_invitation_gets_the_rules(client: Client) -> None:
    [(_, text)] = await client.send(ALI, "/uno")
    replies = await client.send(VALI, f"/start {find_code(text)}", with_rules=True)

    assert (VALI, texts.RULES) in replies


@pytest.mark.parametrize("command", ["/rules", texts.RULES_BUTTON])
async def test_rules_on_request(client: Client, command: str) -> None:
    await client.send(ALI, "/start")

    assert await client.send(ALI, command, with_rules=True) == [(ALI, texts.RULES)]
    assert await client.send(ALI, "/rules", group=True, with_rules=True) == [(GROUP, texts.RULES)]


@pytest.mark.parametrize(("command", "reply"), [("/start", texts.START), ("/help", texts.HELP)])
async def test_greeting_and_help(client: Client, command: str, reply: str) -> None:
    assert await client.send(ALI, command) == [(ALI, reply)]


async def test_commands_register_the_sender(client: Client, sessions: Sessions) -> None:
    await client.send(ALI, "/start")
    await client.send(ALI, "/help")

    assert await count_users(sessions) == 1


async def test_ordinary_group_messages_are_ignored(client: Client, sessions: Sessions) -> None:
    assert await client.send(ALI, "salom", group=True) == []
    assert await count_users(sessions) == 0


async def test_anonymous_admin_is_not_registered(client: Client, sessions: Sessions) -> None:
    replies = await client.send(1087968824, "/uno", group=True, is_bot=True)

    assert replies == [(GROUP, texts.ANONYMOUS)]
    assert await count_users(sessions) == 0


async def test_private_invitation_flow(client: Client) -> None:
    [(chat, text)] = await client.send(ALI, "/uno")
    code = find_code(text)
    assert chat == ALI
    assert f"https://t.me/TestUnoBot?start={code}" in text
    assert "1/10" in text
    assert client.button_url().startswith("https://t.me/share/url?url=https%3A%2F%2Ft.me")

    guest, owner = await client.send(VALI, f"/start {code}")
    assert guest[0] == VALI
    assert "qo'shildingiz" in guest[1]
    assert owner == (ALI, "User22 xonaga qo'shildi. O'yinchilar: 2/10")

    [(chat, text)] = await client.send(VALI, f"/start {code}")
    assert chat == VALI
    assert "allaqachon" in text


async def test_group_invitation_flow(client: Client) -> None:
    [(chat, text)] = await client.send(ALI, "/uno@TestUnoBot", group=True)
    code = find_code(text)
    assert chat == GROUP
    assert client.button_url() == f"https://t.me/TestUnoBot?start={code}"

    [(_, again)] = await client.send(VALI, "/uno", group=True)
    assert find_code(again) == code

    _, announcement = await client.send(VALI, f"/start {code}")
    assert announcement == (GROUP, "User22 xonaga qo'shildi. O'yinchilar: 2/10")


async def test_commands_for_other_bots_are_ignored(client: Client) -> None:
    assert await client.send(ALI, "/uno@AnotherBot", group=True) == []


async def test_links_open_the_mini_app_once_it_exists(
    client: Client, telegram: FakeTelegram
) -> None:
    telegram.has_main_web_app = True

    [(_, text)] = await client.send(ALI, "/uno")

    assert f"https://t.me/TestUnoBot?startapp={find_code(text)}" in text


async def test_private_chats_have_a_button_that_opens_the_game(client: Client) -> None:
    client.dispatcher["web_app_url"] = "https://uno.example.com"

    def buttons() -> list[str | None]:
        markup = client.telegram.sent[0].reply_markup
        assert isinstance(markup, InlineKeyboardMarkup)
        return [app.url if (app := row[0].web_app) else None for row in markup.inline_keyboard]

    [(_, text)] = await client.send(ALI, "/uno")
    assert buttons() == [None, "https://uno.example.com"]
    await client.send(VALI, f"/start {find_code(text)}")
    assert buttons() == ["https://uno.example.com"]
    # Telegram refuses such buttons in groups.
    await client.send(ALI, "/uno", group=True)
    assert buttons() == [None]


async def test_unknown_invitation(client: Client) -> None:
    [(_, text)] = await client.send(ALI, "/start NOSUCHCODE")

    assert "topilmadi" in text


async def test_guest_joins_even_if_the_owner_blocked_the_bot(
    client: Client, telegram: FakeTelegram
) -> None:
    [(_, text)] = await client.send(ALI, "/uno")
    telegram.blocked_by.add(ALI)

    [(chat, reply)] = await client.send(VALI, f"/start {find_code(text)}")

    assert chat == VALI
    assert "2/10" in reply


async def test_profile(client: Client, sessions: Sessions) -> None:
    [(_, text)] = await client.send(ALI, "/profile")
    assert "O'yinlar: 0" in text
    assert "(0%)" in text

    async with sessions.begin() as db:
        await db.execute(update(UserStatistics).values(games_played=3, wins=2, total_score=70))
    [(_, text)] = await client.send(ALI, "/profile")

    assert text == "User11\n\nO'yinlar: 3\nG'alabalar: 2 (67%)\nMag'lubiyatlar: 1\nOchko: 70"


async def test_leaderboard(client: Client, sessions: Sessions) -> None:
    assert await client.send(ALI, "/leaderboard") == [(ALI, texts.NO_LEADERS)]

    async with sessions.begin() as db:
        await db.execute(update(UserStatistics).values(games_played=3, wins=2, total_score=70))
    [(_, text)] = await client.send(ALI, "/leaderboard")

    assert "1. User11: 2 g'alaba, 70 ochko" in text


async def test_unexpected_error_is_reported(
    client: Client, monkeypatch: pytest.MonkeyPatch, caplog: pytest.LogCaptureFixture
) -> None:
    async def fail(*args: object) -> None:
        raise RuntimeError("secret detail")

    monkeypatch.setattr("app.bot.handlers.statistics.get_leaderboard", fail)

    assert await client.send(ALI, "/leaderboard") == [(ALI, texts.ERROR)]
    assert "secret detail" in caplog.text
