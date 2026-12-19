from typing import Annotated

from fastapi import APIRouter, Query

from app.api.dependencies import CurrentUser, Db
from app.repositories.users import get_leaderboard
from app.schemas.users import LeaderboardRow, PublicUser, Statistics

router = APIRouter(prefix="/leaderboard", tags=["leaderboard"])


@router.get("")
async def leaderboard(
    _: CurrentUser, db: Db, limit: Annotated[int, Query(ge=1, le=100)] = 20
) -> list[LeaderboardRow]:
    return [
        LeaderboardRow(place=place, user=PublicUser.of(user), statistics=Statistics.of(stats))
        for place, (user, stats) in enumerate(await get_leaderboard(db, limit), start=1)
    ]
