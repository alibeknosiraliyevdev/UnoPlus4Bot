"""HTTP API: `uvicorn app.main:app`."""

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Literal

from aiogram import Bot
from fastapi import FastAPI
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import create_async_engine

from app.api.errors import register_error_handlers
from app.api.v1 import router
from app.config import ApiSettings, DatabaseSettings
from app.database import create_sessions
from app.realtime import websocket
from app.realtime.changes import RoomChanges
from app.realtime.clock import run_clock
from app.realtime.notices import run_notices


class Health(BaseModel):
    status: Literal["ok"] = "ok"


async def health() -> Health:
    """Report that the process is up. Does not check the database."""
    return Health()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = ApiSettings()
    url = DatabaseSettings().url
    engine = create_async_engine(url)
    sessions = create_sessions(engine)
    changes = RoomChanges()
    # Only for sending requests to Telegram. The bot process receives the updates.
    async with Bot(settings.bot_token.get_secret_value()) as bot:
        app.state.settings = settings
        app.state.sessions = sessions
        app.state.changes = changes
        app.state.bot = bot
        background = [
            asyncio.create_task(changes.listen(url)),
            asyncio.create_task(run_clock(sessions)),
            asyncio.create_task(run_notices(sessions, bot)),
        ]
        yield
        for task in background:
            task.cancel()
        await asyncio.gather(*background, return_exceptions=True)
    await engine.dispose()


def create_app() -> FastAPI:
    app = FastAPI(title="UNO Telegram Platform", version="0.1.0", lifespan=lifespan)
    app.get("/health")(health)
    app.include_router(router)
    app.include_router(websocket.router)
    register_error_handlers(app)
    return app


app = create_app()
