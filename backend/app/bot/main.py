"""Bot process: `python -m app.bot.main`."""

import asyncio
import contextlib
import logging
import sys

from aiogram import Bot, Dispatcher
from pydantic import ValidationError

from app.bot.handlers import common
from app.config import Settings


def create_dispatcher() -> Dispatcher:
    dispatcher = Dispatcher()
    dispatcher.include_router(common.create_router())
    return dispatcher


async def run(settings: Settings) -> None:
    """Receive updates by long polling until stopped."""
    dispatcher = create_dispatcher()
    async with Bot(token=settings.bot_token.get_secret_value()) as bot:
        await dispatcher.start_polling(bot)


def main() -> int:
    try:
        settings = Settings()
    except ValidationError as error:
        print(f"Invalid configuration, see .env.example.\n{error}", file=sys.stderr)
        return 1

    logging.basicConfig(
        level=settings.log_level,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    with contextlib.suppress(KeyboardInterrupt):
        asyncio.run(run(settings))
    return 0


if __name__ == "__main__":
    sys.exit(main())
