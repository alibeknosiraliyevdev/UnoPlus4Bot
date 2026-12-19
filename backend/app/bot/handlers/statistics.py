"""Profile and leaderboard."""

from aiogram import Router
from aiogram.filters import Command
from aiogram.types import Message

from app.bot import texts
from app.database import Sessions
from app.models import User
from app.repositories.users import get_leaderboard, get_statistics


async def handle_profile(message: Message, user: User, sessions: Sessions) -> None:
    async with sessions() as db:
        stats = await get_statistics(db, user.id)
    await message.answer(texts.profile(user, stats))


async def handle_leaderboard(message: Message, sessions: Sessions) -> None:
    async with sessions() as db:
        rows = await get_leaderboard(db)
    await message.answer(texts.leaderboard(rows) if rows else texts.NO_LEADERS)


def create_router() -> Router:
    router = Router(name="statistics")
    router.message.register(handle_profile, Command("profile"))
    router.message.register(handle_leaderboard, Command("leaderboard"))
    return router
