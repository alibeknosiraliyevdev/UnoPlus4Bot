from datetime import UTC, datetime

import pytest
from aiogram import Bot
from aiogram.types import Chat, Message, Update, User
from conftest import RecordingSession

from app.bot.handlers.common import HELP_TEXT, START_TEXT
from app.bot.main import create_dispatcher


def text_update(text: str) -> Update:
    return Update(
        update_id=1,
        message=Message(
            message_id=1,
            date=datetime.now(UTC),
            chat=Chat(id=42, type="private"),
            from_user=User(id=42, is_bot=False, first_name="Test"),
            text=text,
        ),
    )


@pytest.mark.parametrize(("command", "reply"), [("/start", START_TEXT), ("/help", HELP_TEXT)])
async def test_command_replies(
    bot: Bot, session: RecordingSession, command: str, reply: str
) -> None:
    await create_dispatcher().feed_update(bot, text_update(command))

    assert [(m.chat_id, m.text) for m in session.sent] == [(42, reply)]


async def test_ignores_other_text(bot: Bot, session: RecordingSession) -> None:
    await create_dispatcher().feed_update(bot, text_update("hello"))

    assert session.sent == []
