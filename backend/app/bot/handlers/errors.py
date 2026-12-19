"""Last resort for unexpected errors."""

import logging

from aiogram.types import ErrorEvent

from app.bot import texts

logger = logging.getLogger(__name__)


async def handle_error(event: ErrorEvent) -> None:
    logger.error("Update %s failed", event.update.update_id, exc_info=event.exception)
    if event.update.message:
        await event.update.message.answer(texts.ERROR)
