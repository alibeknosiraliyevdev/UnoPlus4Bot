from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import User, UserStatistics
from app.repositories.users import get_leaderboard, get_statistics, save_user


async def register(db: AsyncSession, telegram_id: int, name: str = "Ali") -> User:
    return await save_user(
        db, telegram_id=telegram_id, first_name=name, last_name=None, username=None
    )


async def test_first_visit_creates_user_with_empty_statistics(db: AsyncSession) -> None:
    user = await register(db, 100)

    stats = await get_statistics(db, user.id)
    assert (user.telegram_id, stats.games_played, stats.wins) == (100, 0, 0)


async def test_later_visits_update_names_and_keep_the_rest(db: AsyncSession) -> None:
    user = await register(db, 100, "Ali")
    user.photo_url = "https://example.com/photo.jpg"
    await db.execute(update(UserStatistics).values(games_played=3, wins=1))
    await db.flush()

    again = await save_user(
        db, telegram_id=100, first_name="Vali", last_name="Aliyev", username="vali"
    )

    assert again.id == user.id
    assert (again.first_name, again.last_name, again.username) == ("Vali", "Aliyev", "vali")
    assert again.photo_url == "https://example.com/photo.jpg"
    assert (await get_statistics(db, user.id)).wins == 1


async def test_leaderboard_order_and_limit(db: AsyncSession) -> None:
    records = {"new": (0, 0, 0), "low": (9, 1, 90), "top": (3, 2, 10), "mid": (3, 1, 95)}
    for number, (name, (games, wins, score)) in enumerate(records.items()):
        user = await register(db, number, name)
        await db.execute(
            update(UserStatistics)
            .where(UserStatistics.user_id == user.id)
            .values(games_played=games, wins=wins, total_score=score)
        )

    names = [user.first_name for user, _ in await get_leaderboard(db)]

    assert names == ["top", "mid", "low"]  # someone who never played is not ranked
    assert len(await get_leaderboard(db, limit=1)) == 1
