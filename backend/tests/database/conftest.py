"""Fixtures for tests that need the PostgreSQL server started by scripts.dev_db."""

import asyncio
from collections.abc import AsyncIterator, Iterator
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import URL, NullPool, text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from app.config import DatabaseSettings

ALEMBIC_INI = Path(__file__).resolve().parents[2] / "alembic.ini"


async def _execute_on_server(server: URL, statement: str) -> None:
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
        asyncio.run(_execute_on_server(server, f"CREATE DATABASE {name}"))
    except OSError as error:
        pytest.fail(f"PostgreSQL is not reachable, run `python -m scripts.dev_db start`: {error}")
    config = Config(ALEMBIC_INI)
    config.attributes["url"] = server.set(database=name)
    yield config
    asyncio.run(_execute_on_server(server, f"DROP DATABASE {name} WITH (FORCE)"))


@pytest.fixture(scope="session")
def database_url(alembic_config: Config) -> URL:
    """The test database with all migrations applied."""
    command.upgrade(alembic_config, "head")
    url = alembic_config.attributes["url"]
    assert isinstance(url, URL)
    return url


@pytest.fixture
async def db(database_url: URL) -> AsyncIterator[AsyncSession]:
    """A session whose changes are rolled back after the test."""
    engine = create_async_engine(database_url, poolclass=NullPool)
    async with engine.connect() as connection:
        transaction = await connection.begin()
        async with AsyncSession(
            connection, expire_on_commit=False, join_transaction_mode="create_savepoint"
        ) as session:
            yield session
        await transaction.rollback()
    await engine.dispose()
