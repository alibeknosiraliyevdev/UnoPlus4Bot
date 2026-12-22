import asyncio

from alembic import command
from alembic.config import Config
from sqlalchemy import URL, NullPool, inspect
from sqlalchemy.ext.asyncio import create_async_engine

from app.models import Base

EXPECTED_TABLES = {
    "users",
    "user_statistics",
    "game_rooms",
    "game_players",
    "games",
    "game_results",
    "game_history",
    "game_messages",
    "user_achievements",
    "room_invitations",
    "room_messages",
    "removal_votes",
    "user_activity",
    "daily_reports",
    "complaints",
    "game_notices",
}


def table_names(url: URL) -> set[str]:
    async def read() -> set[str]:
        engine = create_async_engine(url, poolclass=NullPool)
        async with engine.connect() as connection:
            names = await connection.run_sync(lambda sync: inspect(sync).get_table_names())
        await engine.dispose()
        return set(names) - {"alembic_version"}

    return asyncio.run(read())


def test_migrations_create_planned_tables(database_url: URL) -> None:
    assert table_names(database_url) == EXPECTED_TABLES
    assert set(Base.metadata.tables) == EXPECTED_TABLES


def test_migrations_match_models(alembic_config: Config, database_url: URL) -> None:
    command.check(alembic_config)


def test_migrations_can_be_reverted(alembic_config: Config, database_url: URL) -> None:
    command.downgrade(alembic_config, "base")
    try:
        assert table_names(database_url) == set()
    finally:
        command.upgrade(alembic_config, "head")

    assert table_names(database_url) == EXPECTED_TABLES
