"""Messages the bot sends on its own, not as replies."""

import logging

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError
from aiogram.types import InlineKeyboardMarkup

from app.bot import texts
from app.models import Complaint, User
from app.services.rooms import RoomInfo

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


async def send_profile_link(bot: Bot, admin_id: int, user: User) -> bool:
    """Send the admin the user's name, which opens the profile when tapped."""
    message = texts.profile_link(user)
    try:
        await bot.send_message(admin_id, **message.as_kwargs())
    except TelegramAPIError as error:
        logger.warning("Profile link not delivered: %s", error.message)
        return False
    return True


async def notify_player_joined(bot: Bot, info: RoomInfo, player: User, owner: User) -> None:
    # In a private chat, the chat ID is the user's Telegram ID.
    chat_id = info.room.telegram_chat_id or owner.telegram_id
    await notify(bot, chat_id, texts.player_joined(player, info))
