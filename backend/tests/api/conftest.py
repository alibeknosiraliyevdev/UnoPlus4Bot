import asyncio
from collections.abc import AsyncIterator
from contextlib import nullcontext

import pytest
import uvicorn
from aiogram import Bot
from conftest import FAKE_TOKEN
from httpx2 import ASGITransport, AsyncClient
from pydantic import SecretStr
from sqlalchemy import URL

from api.helpers import Player, sign_in
from app import main
from app.config import ApiSettings
from app.database import Sessions
from app.main import create_app
from app.realtime import changes, clock, notices


def make_client(
    sessions: Sessions, bot: Bot, voice: tuple[str, str, str] = ("", "", "")
) -> AsyncClient:
    """`voice` is the address, key and secret of a LiveKit server."""
    app = create_app()
    app.state.settings = ApiSettings(
        bot_token=SecretStr(FAKE_TOKEN),
        jwt_secret=SecretStr("test-secret-" * 4),
        admin_id=99,
        livekit_url=voice[0],
        livekit_api_key=voice[1],
        livekit_api_secret=SecretStr(voice[2]),
    )
    app.state.sessions = sessions
    app.state.bot = bot
    transport = ASGITransport(app=app, raise_app_exceptions=False)
    return AsyncClient(transport=transport, base_url="http://test")


@pytest.fixture
async def http(sessions: Sessions, bot: Bot) -> AsyncIterator[AsyncClient]:
    async with make_client(sessions, bot) as client:
        yield client


@pytest.fixture
async def concurrent_http(committed_sessions: Sessions, bot: Bot) -> AsyncIterator[AsyncClient]:
    """A client whose simultaneous requests use separate database connections."""
    async with make_client(committed_sessions, bot) as client:
        yield client


@pytest.fixture
async def players(http: AsyncClient) -> list[Player]:
    return [await sign_in(http, number) for number in (1, 2, 3)]


@pytest.fixture
async def server(
    database_url: URL, committed_sessions: Sessions, bot: Bot, monkeypatch: pytest.MonkeyPatch
) -> AsyncIterator[AsyncClient]:
    """A client of the whole API process, running on a real port with its background jobs."""
    for name, value in {
        "BOT_TOKEN": FAKE_TOKEN,
        "JWT_SECRET": "test-secret-" * 4,
        "POSTGRES_HOST": database_url.host,
        "POSTGRES_PORT": database_url.port,
        "POSTGRES_USER": database_url.username,
        "POSTGRES_PASSWORD": database_url.password,
        "POSTGRES_DB": database_url.database,
    }.items():
        monkeypatch.setenv(name, str(value))
    monkeypatch.setattr(main, "Bot", lambda token: bot)
    monkeypatch.setattr(clock, "TICK_SECONDS", 0.05)
    monkeypatch.setattr(notices, "PAUSE_SECONDS", 0.05)
    monkeypatch.setattr(changes, "CHECK_SECONDS", 1)
    monkeypatch.setattr(changes, "RETRY_SECONDS", 0.05)

    app = create_app()
    process = uvicorn.Server(uvicorn.Config(app, port=0, log_level="error"))
    monkeypatch.setattr(process, "capture_signals", nullcontext)
    running = asyncio.create_task(process.serve())
    while not process.started:
        assert not running.done(), "the server did not start"
        await asyncio.sleep(0.01)
    port = process.servers[0].sockets[0].getsockname()[1]
    async with AsyncClient(base_url=f"http://127.0.0.1:{port}") as client:
        yield client
    process.should_exit = True
    await running


@pytest.fixture
async def crowd(concurrent_http: AsyncClient) -> AsyncIterator[list[Player]]:
    yield [await sign_in(concurrent_http, number) for number in range(1, 7)]
