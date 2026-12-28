from datetime import UTC, date, datetime

import pytest
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import Game, User, UserActivity
from app.services import activity
from app.services.activity import get_report, note_activity
from app.services.games import start_game
from app.services.rooms import join_room, open_private_room
from services.test_users import register

TODAY = date(2026, 12, 22)


@pytest.fixture(autouse=True)
def fixed_day(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(activity, "today", lambda: TODAY)


async def test_each_day_counts_a_person_once(db: AsyncSession) -> None:
    ali, vali = await register(db, 1), await register(db, 2)
    for user in (ali, ali, vali):
        await note_activity(db, user.id)
    db.add(UserActivity(user_id=ali.id, day=date(2026, 12, 20)))
    db.add(UserActivity(user_id=ali.id, day=date(2026, 12, 15)))  # more than a week ago
    await db.flush()

    report = await get_report(db)

    assert len(report.days) == 7
    assert [counts.day for counts in report.days][:3] == [
        TODAY,
        date(2026, 12, 21),
        date(2026, 12, 20),
    ]
    assert [counts.active for counts in report.days] == [2, 0, 1, 0, 0, 0, 0]
    assert (report.active, report.users) == (2, 2)
    assert report.active_since == date(2026, 12, 15)


async def test_new_users_are_counted_by_the_day_in_uzbekistan(db: AsyncSession) -> None:
    late_evening = await register(db, 1)
    afternoon = await register(db, 2)
    for user, moment in [
        # 01:00 on the 22nd in Tashkent.
        (late_evening, datetime(2026, 12, 21, 20, 0, tzinfo=UTC)),
        (afternoon, datetime(2026, 12, 21, 10, 0, tzinfo=UTC)),
    ]:
        await db.execute(update(User).where(User.id == user.id).values(created_at=moment))

    report = await get_report(db)

    assert [counts.new for counts in report.days][:2] == [1, 1]


async def test_started_games_are_counted(db: AsyncSession) -> None:
    owner, guest = await register(db, 1), await register(db, 2)
    info = await open_private_room(db, owner.id)
    await join_room(db, guest.id, info.code)
    await start_game(db, info.room.id, owner.id)
    moment = datetime(2026, 12, 21, 12, 0, tzinfo=UTC)
    await db.execute(update(Game).values(started_at=moment))

    report = await get_report(db)

    assert [counts.games for counts in report.days][:3] == [0, 1, 0]
