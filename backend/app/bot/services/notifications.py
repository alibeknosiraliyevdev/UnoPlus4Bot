"""Messages the bot sends on its own, not as replies."""

import logging
from collections.abc import Iterable, Sequence

from aiogram import Bot
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.types import InlineKeyboardMarkup

from app.bot import texts
from app.bot.keyboards import rooms as keyboards
from app.game_engine import PlayerResult

logger = logging.getLogger(__name__)


async def notify(
    bot: Bot, chat_id: int, text: str, keyboard: InlineKeyboardMarkup | None = None
) -> bool:
    """Send a message. Return False if the chat blocked the bot, never started it or is gone."""
    try:
        await bot.send_message(chat_id, text, reply_markup=keyboard)
    except (TelegramForbiddenError, TelegramBadRequest) as error:
        logger.warning("Notification not delivered: %s", error.message)
        return False
    return True


async def notify_game_started(bot: Bot, chat_ids: Iterable[int], link: str) -> None:
    for chat_id in chat_ids:
        await notify(bot, chat_id, texts.GAME_STARTED, keyboards.join(link))


async def notify_game_finished(
    bot: Bot, chat_ids: Iterable[int], standings: Sequence[tuple[str, PlayerResult]]
) -> None:
    for chat_id in chat_ids:
        await notify(bot, chat_id, texts.game_finished(standings))
