"""Bot process: `python -m app.bot.main`."""

import asyncio
import contextlib
import logging
import sys
from typing import Never

from aiogram import Bot, Dispatcher
from aiogram.exceptions import TelegramAPIError
from aiogram.types import BotCommand, BotCommandScopeChat, MenuButtonWebApp, WebAppInfo
from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from app.bot import texts
from app.bot.handlers import admin, common, complaints, errors, mic_test, rooms, statistics
from app.bot.middleware import RegisterUser
from app.config import DatabaseSettings, Settings
from app.database import Sessions, create_sessions

logger = logging.getLogger(__name__)

RETRY_SECONDS = 5


def create_dispatcher(
    sessions: Sessions, admin_id: int | None, web_app_url: str | None = None
) -> Dispatcher:
    dispatcher = Dispatcher(sessions=sessions, admin_id=admin_id, web_app_url=web_app_url)
    # Complaints and the admin's tools come first, to notice when someone stops writing.
    # Invitations in `rooms` must be checked before the plain /start in `common`.
    for module in (complaints, admin, rooms, statistics, mic_test, common):
        router = module.create_router()
        router.message.middleware(RegisterUser())
        dispatcher.include_router(router)
    dispatcher.include_router(rooms.create_service_router())
    dispatcher.errors.register(errors.handle_error)
    return dispatcher


def _commands(names: dict[str, str]) -> list[BotCommand]:
    return [BotCommand(command=name, description=text) for name, text in names.items()]


async def publish_commands(bot: Bot, admin_id: int | None) -> None:
    await bot.set_my_commands(_commands(texts.COMMANDS))
    if admin_id is None:
        return
    try:
        await bot.set_my_commands(
            _commands(texts.COMMANDS | texts.ADMIN_COMMANDS),
            scope=BotCommandScopeChat(chat_id=admin_id),
        )
    except TelegramAPIError:
        logger.warning("The admin's menu was not set. Has the admin pressed Start in the bot?")


async def receive_updates(
    bot: Bot, sessions: Sessions, settings: Settings, *, handle_signals: bool = True
) -> None:
    """Long polling until stopped."""
    await publish_commands(bot, settings.admin_id)
    if settings.web_app_url:
        # The button next to the text field in private chats.
        app = WebAppInfo(url=settings.web_app_url)
        await bot.set_chat_menu_button(
            menu_button=MenuButtonWebApp(text=texts.MENU_BUTTON, web_app=app)
        )
    dispatcher = create_dispatcher(sessions, settings.admin_id, settings.web_app_url)
    await dispatcher.start_polling(bot, handle_signals=handle_signals, close_bot_session=False)


async def keep_receiving_updates(bot: Bot, sessions: Sessions, settings: Settings) -> Never:
    """For a process that does more than this: survive failures and leave signals alone."""
    while True:
        try:
            await receive_updates(bot, sessions, settings, handle_signals=False)
        except Exception:
            logger.exception("The bot stopped and will start again")
        await asyncio.sleep(RETRY_SECONDS)


async def run(settings: Settings, database: DatabaseSettings) -> int:
    engine = create_async_engine(database.url)
    try:
        try:
            async with engine.connect() as connection:
                await connection.execute(text("SELECT 1"))
        except OSError:
            logger.error("Database is not reachable. Run: python -m scripts.dev_db start")
            return 1
        async with Bot(token=settings.bot_token.get_secret_value()) as bot:
            await receive_updates(bot, create_sessions(engine), settings)
    finally:
        await engine.dispose()
    return 0


def main() -> int:
    try:
        settings, database = Settings(), DatabaseSettings()
    except ValidationError as error:
        print(f"Invalid configuration, see .env.example.\n{error}", file=sys.stderr)
        return 1

    settings.configure_logging()
    with contextlib.suppress(KeyboardInterrupt):
        return asyncio.run(run(settings, database))
    return 0


if __name__ == "__main__":
    sys.exit(main())
