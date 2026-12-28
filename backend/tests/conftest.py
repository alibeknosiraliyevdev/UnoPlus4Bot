import asyncio
from collections.abc import AsyncGenerator, AsyncIterator, Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from aiogram import Bot
from aiogram.client.session.base import BaseSession
from aiogram.exceptions import TelegramBadRequest, TelegramForbiddenError
from aiogram.methods import (
    CopyMessage,
    GetChatMember,
    GetMe,
    SendDocument,
    SendMessage,
    SetChatMenuButton,
    SetMyCommands,
    TelegramMethod,
)
from aiogram.types import (
    BotCommandScopeChat,
    BotFullInfo,
    Chat,
    ChatMember,
    ChatMemberMember,
    MenuButtonUnion,
    Message,
    MessageId,
    User,
)
from alembic import command
from alembic.config import Config
from sqlalchemy import URL, NullPool, text
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncSession, create_async_engine
from sqlalchemy.ext.asyncio import async_sessionmaker as sessionmaker

from app.config import ApiSettings, DatabaseSettings, Settings
from app.database import Sessions

FAKE_TOKEN = "123456:fake-token-for-tests"
ALEMBIC_INI = Path(__file__).resolve().parents[1] / "alembic.ini"


def pytest_collection_modifyitems(items: list[pytest.Item]) -> None:
    """Mark tests that need PostgreSQL, so `-m "not database"` can skip them."""
    for item in items:
        if "alembic_config" in getattr(item, "fixturenames", ()):
            item.add_marker("database")


@pytest.fixture(autouse=True)
def env_file(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Path:
    """Keep every test away from the real `.env`; return the path read instead."""
    for name in (
        "BOT_TOKEN",
        "ADMIN_ID",
        "BACKUP_PASSWORD",
        "JWT_SECRET",
        "LOG_LEVEL",
        "RUN_BOT",
        "WEB_APP_URL",
        "RAILWAY_PUBLIC_DOMAIN",
        "POSTGRES_PASSWORD",
        "POSTGRES_PORT",
        "DATABASE_URL",
    ):
        monkeypatch.delenv(name, raising=False)
    path = tmp_path / ".env"
    for settings in (Settings, ApiSettings, DatabaseSettings):
        monkeypatch.setitem(settings.model_config, "env_file", path)
    return path


# Telegram


class FakeTelegram(BaseSession):
    """Records outgoing messages instead of calling Telegram."""

    def __init__(self) -> None:
        super().__init__()
        self.sent: list[SendMessage] = []
        self.documents: list[SendDocument] = []
        self.commands: list[str] = []
        # Menus set for single chats, and chats Telegram does not know.
        self.chat_commands: dict[int, list[str]] = {}
        self.unknown_chats: set[int] = set()
        # (chat_id, from_chat_id, message_id) of copied messages.
        self.copied: list[tuple[int, int, int]] = []
        self.menu_button: MenuButtonUnion | None = None
        self.blocked_by: set[int] = set()
        self.has_main_web_app = False
        # People Telegram answers about; everyone else is an ordinary member of every group.
        self.group_members: dict[int, ChatMember | str] = {}

    async def make_request(
        self,
        bot: Bot,
        method: TelegramMethod[Any],
        timeout: int | None = None,  # noqa: ASYNC109 - signature set by aiogram
    ) -> Any:
        match method:
            case GetMe():
                return BotFullInfo(
                    id=bot.id,
                    is_bot=True,
                    first_name="UNO",
                    username="TestUnoBot",
                    has_main_web_app=self.has_main_web_app,
                    can_join_groups=True,
                    can_read_all_group_messages=False,
                    supports_guest_queries=False,
                    supports_inline_queries=False,
                    needs_inline_query_location=False,
                    can_connect_to_business=False,
                    has_topics_enabled=False,
                    allows_users_to_create_topics=False,
                    has_topic_sidebar=False,
                    can_manage_bots=False,
                    supports_join_request_queries=False,
                )
            case SetMyCommands():
                names = [command.command for command in method.commands]
                if isinstance(method.scope, BotCommandScopeChat):
                    assert isinstance(method.scope.chat_id, int)
                    if method.scope.chat_id in self.unknown_chats:
                        raise TelegramBadRequest(method, "Bad Request: chat not found")
                    self.chat_commands[method.scope.chat_id] = names
                else:
                    self.commands = names
                return True
            case CopyMessage():
                assert isinstance(method.chat_id, int)
                assert isinstance(method.from_chat_id, int)
                if method.chat_id in self.blocked_by:
                    raise TelegramForbiddenError(method, "bot was blocked by the user")
                self.copied.append((method.chat_id, method.from_chat_id, method.message_id))
                return MessageId(message_id=len(self.copied))
            case SetChatMenuButton():
                self.menu_button = method.menu_button
                return True
            case GetChatMember():
                member = self.group_members.get(method.user_id)
                if isinstance(member, str):
                    raise TelegramBadRequest(method, f"Bad Request: {member}")
                user = User(id=method.user_id, is_bot=False, first_name="User")
                return member or ChatMemberMember(user=user)
            case SendDocument():
                assert isinstance(method.chat_id, int)
                if method.chat_id in self.blocked_by:
                    raise TelegramForbiddenError(method, "bot was blocked by the user")
                self.documents.append(method)
                return Message(
                    message_id=len(self.documents),
                    date=datetime.now(UTC),
                    chat=Chat(id=method.chat_id, type="private"),
                )
            case SendMessage():
                assert isinstance(method.chat_id, int)
                if method.chat_id in self.blocked_by:
                    raise TelegramForbiddenError(method, "bot was blocked by the user")
                self.sent.append(method)
                return Message(
                    message_id=len(self.sent),
                    date=datetime.now(UTC),
                    chat=Chat(id=method.chat_id, type="private"),
                    text=method.text,
                )
        raise AssertionError(f"unexpected API call: {method!r}")

    async def stream_content(self, *args: Any, **kwargs: Any) -> AsyncGenerator[bytes, None]:
        raise AssertionError("tests must not download files")
        yield b""

    async def close(self) -> None:
        pass


@pytest.fixture
def telegram() -> FakeTelegram:
    return FakeTelegram()


@pytest.fixture
def bot(telegram: FakeTelegram) -> Bot:
    return Bot(token=FAKE_TOKEN, session=telegram)


# Database


async def execute_on_server(server: URL, statement: str) -> None:
    engine = create_async_engine(server, poolclass=NullPool, isolation_level="AUTOCOMMIT")
    async with engine.connect() as connection:
        await connection.execute(text(statement))
    await engine.dispose()


@pytest.fixture(scope="session")
def alembic_config() -> Iterator[Config]:
    """Alembic pointed at a new, empty database that is dropped after the tests."""
    server = DatabaseSettings().url
    name = f"uno_test_{uuid4().hex}"
    try:
        asyncio.run(execute_on_server(server, f"CREATE DATABASE {name}"))
    except OSError as error:
        pytest.fail(f"PostgreSQL is not reachable, run `python -m scripts.dev_db start`: {error}")
    config = Config(ALEMBIC_INI)
    config.attributes["url"] = server.set(database=name)
    yield config
    asyncio.run(execute_on_server(server, f"DROP DATABASE {name} WITH (FORCE)"))


@pytest.fixture(scope="session")
def database_url(alembic_config: Config) -> URL:
    """The test database with all migrations applied."""
    command.upgrade(alembic_config, "head")
    url = alembic_config.attributes["url"]
    assert isinstance(url, URL)
    return url


@pytest.fixture
async def connection(database_url: URL) -> AsyncIterator[AsyncConnection]:
    """A connection whose changes are rolled back after the test."""
    engine = create_async_engine(database_url, poolclass=NullPool)
    async with engine.connect() as connection:
        transaction = await connection.begin()
        yield connection
        await transaction.rollback()
    await engine.dispose()


@pytest.fixture
def sessions(connection: AsyncConnection) -> Sessions:
    """Session factory for code that commits; the commits are undone after the test."""
    return sessionmaker(
        connection, expire_on_commit=False, join_transaction_mode="create_savepoint"
    )


@pytest.fixture
async def db(sessions: Sessions) -> AsyncIterator[AsyncSession]:
    async with sessions() as session:
        yield session


@pytest.fixture
async def committed_sessions(database_url: URL) -> AsyncIterator[Sessions]:
    """Sessions with their own connections, for concurrency tests. Clears all data afterwards."""
    engine = create_async_engine(database_url, poolclass=NullPool)
    yield sessionmaker(engine, expire_on_commit=False)
    async with engine.begin() as connection:
        await connection.execute(text("TRUNCATE users CASCADE"))
    await engine.dispose()
