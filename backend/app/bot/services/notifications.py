"""Messages the bot sends on its own, not as replies."""

import logging
from collections.abc import Iterable, Sequence

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.types import InlineKeyboardMarkup

from app.bot import texts
from app.bot.keyboards import rooms as keyboards
from app.game_engine import PlayerResult
from app.models import Complaint, User

logger = logging.getLogger(__name__)


async def notify(
    bot: Bot, chat_id: int, text: str, keyboard: InlineKeyboardMarkup | None = None
) -> bool:
    """Send a message. Return False if it fails, for example because the user blocked the bot."""
    try:
        await bot.send_message(chat_id, text, reply_markup=keyboard)
    except TelegramAPIError as error:
        logger.warning("Notification not delivered: %s", error.message)
        return False
    return True


async def notify_admin(bot: Bot, admin_id: int | None, complaint: Complaint, user: User) -> None:
    """Send a saved complaint to the admin, who can also ask for it later."""
    if admin_id is None:
        logger.warning("ADMIN_ID is not set: complaint %s waits in the database", complaint.id)
    else:
        await notify(bot, admin_id, texts.complaint(complaint, user))


async def notify_game_started(bot: Bot, chat_ids: Iterable[int], link: str) -> None:
    for chat_id in chat_ids:
        await notify(bot, chat_id, texts.GAME_STARTED, keyboards.join(link))


async def notify_game_finished(
    bot: Bot, chat_ids: Iterable[int], standings: Sequence[tuple[str, PlayerResult]]
) -> None:
    for chat_id in chat_ids:
        await notify(bot, chat_id, texts.game_finished(standings))
