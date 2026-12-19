"""Alembic environment: applies migrations over the async driver."""

import asyncio
import logging

from alembic import context
from sqlalchemy import Connection, NullPool
from sqlalchemy.ext.asyncio import create_async_engine

from app.config import DatabaseSettings
from app.models import Base

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")


def run_migrations(connection: Connection) -> None:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()


async def main() -> None:
    # Tests pass the URL of their own temporary database.
    url = context.config.attributes.get("url") or DatabaseSettings().url
    engine = create_async_engine(url, poolclass=NullPool)
    async with engine.connect() as connection:
        await connection.run_sync(run_migrations)
    await engine.dispose()


if context.is_offline_mode():
    raise SystemExit("Offline mode (--sql) is not supported.")
asyncio.run(main())
