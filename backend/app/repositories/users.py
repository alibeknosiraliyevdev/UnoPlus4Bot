"""Queries for users and their statistics."""

from collections.abc import Sequence
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.models import Game, GameResult, User, UserStatistics


async def save_user(
    db: AsyncSession,
    *,
    telegram_id: int,
    first_name: str,
    last_name: str | None,
    username: str | None,
    photo_url: str | None = None,
    started_bot: bool = False,
    opened_app: bool = False,
) -> User:
    """Create the user, or update what Telegram reports now. Bots are not told the photo.

    `started_bot` and `opened_app` say where the user is now; what they did before stays noted.
    """
    known: dict[str, Any] = {
        "first_name": first_name,
        "last_name": last_name,
        "username": username,
    }
    if photo_url:
        known["photo_url"] = photo_url
    if started_bot:
        known["started_bot"] = True
    if opened_app:
        known["opened_app"] = True
    query = (
        insert(User)
        .values({"telegram_id": telegram_id, "started_bot": False, **known})
        .on_conflict_do_update(
            index_elements=[User.telegram_id], set_={**known, "updated_at": func.now()}
        )
        .returning(User)
        .execution_options(populate_existing=True)
    )
    user = (await db.scalars(query)).one()
    await db.execute(insert(UserStatistics).values(user_id=user.id).on_conflict_do_nothing())
    return user


async def get_telegram_ids(db: AsyncSession, *, without: int | None = None) -> list[int]:
    """Everyone the bot knows, oldest first, except the one given."""
    query = select(User.telegram_id).order_by(User.id)
    if without is not None:
        query = query.where(User.telegram_id != without)
    return list(await db.scalars(query))


async def mark_rules_sent(db: AsyncSession, user_id: int) -> bool:
    """Note that the user got the rules. False if they had them already."""
    query = (
        update(User)
        .where(User.id == user_id, User.rules_sent_at.is_(None))
        .values(rules_sent_at=func.now())
        .returning(User.id)
    )
    return (await db.scalar(query)) is not None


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


async def get_history(
    db: AsyncSession, user_id: int, limit: int, offset: int
) -> Sequence[tuple[GameResult, Game, int]]:
    """The user's results, newest first, with the number of players in each game."""
    everyone = aliased(GameResult)
    player_count = (
        select(func.count()).where(everyone.game_id == GameResult.game_id).scalar_subquery()
    )
    query = (
        select(GameResult, Game, player_count)
        .join(Game, Game.id == GameResult.game_id)
        .where(GameResult.user_id == user_id)
        .order_by(Game.finished_at.desc(), Game.id)
        .limit(limit)
        .offset(offset)
    )
    return [(result, game, count) for result, game, count in await db.execute(query)]
