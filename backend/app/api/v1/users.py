from typing import Annotated

from fastapi import APIRouter, Query

from app.api.dependencies import CurrentUser, Db
from app.repositories.users import get_history, get_statistics
from app.schemas.users import HistoryRow, Me, Statistics

router = APIRouter(prefix="/users/me", tags=["users"])


@router.get("")
async def me(user: CurrentUser) -> Me:
    return Me.of(user)


@router.get("/stats")
async def my_statistics(user: CurrentUser, db: Db) -> Statistics:
    return Statistics.of(await get_statistics(db, user.id))


@router.get("/history")
async def my_history(
    user: CurrentUser,
    db: Db,
    limit: Annotated[int, Query(ge=1, le=50)] = 20,
    offset: Annotated[int, Query(ge=0, le=10_000)] = 0,
) -> list[HistoryRow]:
    """Finished games, newest first."""
    return [
        HistoryRow(
            game_id=game.id,
            finished_at=game.finished_at,
            placement=result.placement,
            score=result.score,
            player_count=player_count,
        )
        for result, game, player_count in await get_history(db, user.id, limit, offset)
        if game.finished_at
    ]
