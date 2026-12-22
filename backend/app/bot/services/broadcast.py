"""The admin's message to everyone."""

import logging
from asyncio import sleep
from collections.abc import Sequence
from dataclasses import dataclass

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramRetryAfter

logger = logging.getLogger(__name__)

# Telegram lets a bot send about 30 messages a second; stay well below.
SEND_INTERVAL = 0.05
ATTEMPTS = 3


@dataclass(frozen=True)
class Delivery:
    sent: int
    failed: int


async def _copy(bot: Bot, chat_id: int, from_chat_id: int, message_id: int) -> bool:
    for _ in range(ATTEMPTS):
        try:
            await bot.copy_message(
                chat_id=chat_id, from_chat_id=from_chat_id, message_id=message_id
            )
            return True
        except TelegramRetryAfter as error:
            await sleep(error.retry_after)
        except TelegramAPIError:
            # Blocked the bot, never pressed Start in it, or deleted the account.
            return False
    return False


async def send_to_everyone(
    bot: Bot,
    chat_ids: Sequence[int],
    from_chat_id: int,
    message_id: int,
    interval: float = SEND_INTERVAL,
) -> Delivery:
    """Copy the message to every chat, one after another. Copies do not say who wrote them."""
    sent = 0
    for chat_id in chat_ids:
        sent += await _copy(bot, chat_id, from_chat_id, message_id)
        await sleep(interval)
    delivery = Delivery(sent=sent, failed=len(chat_ids) - sent)
    logger.info("Broadcast: %d sent, %d failed", delivery.sent, delivery.failed)
    return delivery
