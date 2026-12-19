"""Queries for users and their statistics."""

from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import User, UserStatistics


async def save_user(
    db: AsyncSession,
    *,
    telegram_id: int,
    first_name: str,
    last_name: str | None,
    username: str | None,
) -> User:
    """Create the user, or update the names Telegram reports now."""
    names = {"first_name": first_name, "last_name": last_name, "username": username}
    query = (
        insert(User)
        .values(telegram_id=telegram_id, **names)
        .on_conflict_do_update(
            index_elements=[User.telegram_id], set_={**names, "updated_at": func.now()}
        )
        .returning(User)
        .execution_options(populate_existing=True)
    )
    user = (await db.scalars(query)).one()
    await db.execute(insert(UserStatistics).values(user_id=user.id).on_conflict_do_nothing())
    return user


async def get_statistics(db: AsyncSession, user_id: int) -> UserStatistics:
    return await db.get_one(UserStatistics, user_id)


async def get_leaderboard(
    db: AsyncSession, limit: int = 10
) -> Sequence[tuple[User, UserStatistics]]:
    """The best players: most wins first, then the highest score."""
    query = (
        select(User, UserStatistics)
        .join(UserStatistics, UserStatistics.user_id == User.id)
        .where(UserStatistics.games_played > 0)
        .order_by(UserStatistics.wins.desc(), UserStatistics.total_score.desc(), User.id)
        .limit(limit)
    )
    return [(user, stats) for user, stats in await db.execute(query)]
