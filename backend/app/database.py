"""Database sessions."""

from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

type Sessions = async_sessionmaker[AsyncSession]


def create_sessions(engine: AsyncEngine) -> Sessions:
    # Async sessions cannot reload objects on access, so keep them usable after a commit.
    return async_sessionmaker(engine, expire_on_commit=False)
