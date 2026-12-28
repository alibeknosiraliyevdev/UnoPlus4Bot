import asyncio
from typing import Any

from alembic import command
from alembic.config import Config
from sqlalchemy import URL, NullPool, inspect, text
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
    "daily_backups",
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


def test_people_from_before_are_not_said_to_have_started_the_bot(
    alembic_config: Config, database_url: URL
) -> None:
    people = [
        (1, "2026-12-22 10:00", None),  # marked by the migration that added the rules
        (2, "2026-12-22 10:00", "photo"),
        (3, "2026-12-23 09:00", None),
        (4, None, "photo"),
    ]

    async def run(statements: list[str]) -> list[tuple[Any, ...]]:
        engine = create_async_engine(database_url, poolclass=NullPool)
        async with engine.begin() as connection:
            for statement in statements:
                result = await connection.execute(text(statement))
            rows = [tuple(row) for row in result] if result.returns_rows else []
        await engine.dispose()
        return rows

    def literal(value: str | None) -> str:
        return f"'{value}'" if value else "NULL"

    command.downgrade(alembic_config, "8a3f6b1d2e47")
    try:
        values = ", ".join(f"({n}, 'A', {literal(at)}, {literal(url)})" for n, at, url in people)
        columns = "telegram_id, first_name, rules_sent_at, photo_url"
        asyncio.run(run([f"INSERT INTO users ({columns}) VALUES {values}"]))
    finally:
        command.upgrade(alembic_config, "head")
    query = "SELECT telegram_id, started_bot, opened_app FROM users ORDER BY telegram_id"
    rows = asyncio.run(run([query]))
    asyncio.run(run(["DELETE FROM users"]))

    assert rows == [(1, None, False), (2, None, True), (3, True, False), (4, False, True)]
