"""Version 1 of the API."""

from fastapi import APIRouter

from app.api.v1 import auth, games, leaderboard, rooms, users

router = APIRouter(prefix="/api/v1")
for module in (auth, users, rooms, games, leaderboard):
    router.include_router(module.router)
