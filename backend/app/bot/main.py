"""Bot process: `python -m app.bot.main`."""

import asyncio
import contextlib
import logging
import sys

from aiogram import Bot, Dispatcher
from aiogram.types import BotCommand
from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.bot import texts
from app.bot.handlers import common, complaints, errors, rooms, statistics
from app.bot.middleware import RegisterUser
from app.config import DatabaseSettings, Settings
from app.database import Sessions, create_sessions

logger = logging.getLogger(__name__)


def create_dispatcher(sessions: Sessions, admin_id: int | None) -> Dispatcher:
    dispatcher = Dispatcher(sessions=sessions, admin_id=admin_id)
    # Complaints come first, to notice when someone stops writing one.
    # Invitations in `rooms` must be checked before the plain /start in `common`.
    for module in (complaints, rooms, statistics, common):
        router = module.create_router()
        router.message.middleware(RegisterUser())
        dispatcher.include_router(router)
    dispatcher.include_router(rooms.create_service_router())
    dispatcher.errors.register(errors.handle_error)
    return dispatcher


async def run(settings: Settings, database: DatabaseSettings) -> int:
    """Receive updates by long polling until stopped."""
    engine = create_async_engine(database.url)
    try:
        try:
            async with engine.connect() as connection:
                await connection.execute(text("SELECT 1"))
        except OSError:
            logger.error("Database is not reachable. Run: python -m scripts.dev_db start")
            return 1
        dispatcher = create_dispatcher(create_sessions(engine), settings.admin_id)
        async with Bot(token=settings.bot_token.get_secret_value()) as bot:
            await bot.set_my_commands(
                [BotCommand(command=name, description=d) for name, d in texts.COMMANDS.items()]
            )
            await dispatcher.start_polling(bot)
    finally:
        await engine.dispose()
    return 0


def main() -> int:
    try:
        settings, database = Settings(), DatabaseSettings()
    except ValidationError as error:
        print(f"Invalid configuration, see .env.example.\n{error}", file=sys.stderr)
        return 1

    logging.basicConfig(
        level=settings.log_level,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    with contextlib.suppress(KeyboardInterrupt):
        return asyncio.run(run(settings, database))
    return 0


if __name__ == "__main__":
    sys.exit(main())
