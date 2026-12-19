from collections.abc import AsyncIterator

import pytest
from aiogram import Bot
from conftest import FAKE_TOKEN
from httpx2 import ASGITransport, AsyncClient
from pydantic import SecretStr

from api.helpers import Player, sign_in
from app.config import ApiSettings
from app.database import Sessions
from app.main import create_app


def make_client(sessions: Sessions, bot: Bot) -> AsyncClient:
    app = create_app()
    app.state.settings = ApiSettings(
        bot_token=SecretStr(FAKE_TOKEN), jwt_secret=SecretStr("test-secret-" * 4)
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
