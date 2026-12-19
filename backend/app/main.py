"""HTTP API: `uvicorn app.main:app`."""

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


class Health(BaseModel):
    status: Literal["ok"] = "ok"


async def health() -> Health:
    """Report that the process is up. Does not check the database."""
    return Health()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    settings = ApiSettings()
    engine = create_async_engine(DatabaseSettings().url)
    # Only for sending requests to Telegram. The bot process receives the updates.
    async with Bot(settings.bot_token.get_secret_value()) as bot:
        app.state.settings = settings
        app.state.sessions = create_sessions(engine)
        app.state.bot = bot
        yield
    await engine.dispose()


def create_app() -> FastAPI:
    app = FastAPI(title="UNO Telegram Platform", version="0.1.0", lifespan=lifespan)
    app.get("/health")(health)
    app.include_router(router)
    register_error_handlers(app)
    return app


app = create_app()
