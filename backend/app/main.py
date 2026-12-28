"""HTTP API: `uvicorn app.main:app`."""

import asyncio
import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from typing import Literal

from aiogram import Bot
from fastapi import FastAPI, Request
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import create_async_engine

from app.api.errors import register_error_handlers
from app.api.mini_app import MINI_APP, MiniApp
from app.api.v1 import router
from app.bot.main import keep_receiving_updates
from app.bot.services.daily_backup import run_daily_backups, usable_password
from app.bot.services.daily_report import run_daily_reports
from app.config import ApiSettings, DatabaseSettings
from app.database import create_sessions
from app.realtime import websocket
from app.realtime.changes import RoomChanges
from app.realtime.clock import run_clock
from app.realtime.notices import run_notices
from app.services.livekit import check_settings

logger = logging.getLogger(__name__)


class Health(BaseModel):
    status: Literal["ok"] = "ok"
    # Whether this process was told to run the bot.
    runs_bot: bool


async def health(request: Request) -> Health:
    """Report that the process is up. Does not check the database."""
    return Health(runs_bot=request.app.state.settings.run_bot)


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = ApiSettings()
    settings.configure_logging()
    url = DatabaseSettings().url
    engine = create_async_engine(url)
    sessions = create_sessions(engine)
    changes = RoomChanges()
    async with Bot(settings.bot_token.get_secret_value()) as bot:
        app.state.settings = settings
        app.state.sessions = sessions
        app.state.changes = changes
        app.state.bot = bot
        background: list[asyncio.Task[None]] = [
            asyncio.create_task(changes.listen(url)),
            asyncio.create_task(run_clock(sessions)),
            asyncio.create_task(run_notices(sessions, bot)),
        ]
        logger.info("RUN_BOT is %s", "on" if settings.run_bot else "off")
        logger.info("Voice chat is %s", "on" if settings.voice_server else "off")
        if settings.voice_server:
            background.append(asyncio.create_task(check_settings(settings.voice_server)))
        if settings.run_bot:
            background.append(asyncio.create_task(keep_receiving_updates(bot, sessions, settings)))
            if settings.admin_id is not None:
                reports = run_daily_reports(bot, sessions, settings.admin_id, settings.web_app_url)
                background.append(asyncio.create_task(reports))
                if password := usable_password(settings.backup_password.get_secret_value()):
                    backups = run_daily_backups(bot, sessions, url, settings.admin_id, password)
                    background.append(asyncio.create_task(backups))
        yield
        for task in background:
            task.cancel()
        await asyncio.gather(*background, return_exceptions=True)
    await engine.dispose()


def create_app(mini_app: Path | None = None) -> FastAPI:
    app = FastAPI(title="UNO Telegram Platform", version="0.1.0", lifespan=lifespan)
    app.get("/health")(health)
    app.include_router(router)
    app.include_router(websocket.router)
    register_error_handlers(app)
    if mini_app:
        # Last, because it answers every address that the routes above do not.
        app.mount("/", MiniApp(mini_app))
    return app


# In development the Mini App comes from Vite and there is nothing to serve here.
app = create_app(MINI_APP if MINI_APP.is_dir() else None)
