"""Greeting and help."""

from aiogram import Router
from aiogram.filters import Command, CommandStart
from aiogram.types import Message

from app.bot import texts


async def handle_start(message: Message) -> None:
    await message.answer(texts.START)


async def handle_help(message: Message) -> None:
    await message.answer(texts.HELP)


def create_router() -> Router:
    """Return a new router: aiogram lets a router have only one parent."""
    router = Router(name="common")
    router.message.register(handle_start, CommandStart())
    router.message.register(handle_help, Command("help"))
    return router
