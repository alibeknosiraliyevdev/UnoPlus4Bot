"""Registers the sender before a handler runs."""

from collections.abc import Awaitable, Callable
from typing import Any

from aiogram import BaseMiddleware
from aiogram.enums import ChatType
from aiogram.types import Message, TelegramObject

from app.bot import texts
from app.database import Sessions
from app.repositories.users import save_user
from app.services.activity import note_activity


class RegisterUser(BaseMiddleware):
    """Save the sender and pass them to the handler as `user`.

    Attach it to a router as an inner middleware: it then runs only for messages the bot handles,
    not for everything people write in a group.
    """

    async def __call__(
        self,
        handler: Callable[[TelegramObject, dict[str, Any]], Awaitable[Any]],
        event: TelegramObject,
        data: dict[str, Any],
    ) -> Any:
        assert isinstance(event, Message)
        sender = event.from_user
        # Anonymous group admins write through a Telegram service bot.
        if sender is None or sender.is_bot:
            await event.answer(texts.ANONYMOUS)
            return None
        sessions: Sessions = data["sessions"]
        async with sessions.begin() as db:
            data["user"] = await save_user(
                db,
                telegram_id=sender.id,
                first_name=sender.first_name,
                last_name=sender.last_name,
                username=sender.username,
                started_bot=event.chat.type == ChatType.PRIVATE,
            )
            await note_activity(db, data["user"].id)
        return await handler(event, data)
