"""Commands that are not tied to a game."""

from aiogram import Router
from aiogram.filters import Command, CommandStart
from aiogram.types import Message

START_TEXT = "Salom! Men UNO botiman. O'yin hali tayyorlanmoqda.\n\nBuyruqlar: /help"
HELP_TEXT = "/start - botni ishga tushirish\n/help - buyruqlar ro'yxati"


async def handle_start(message: Message) -> None:
    await message.answer(START_TEXT)


async def handle_help(message: Message) -> None:
    await message.answer(HELP_TEXT)


def create_router() -> Router:
    """Return a new router: aiogram lets a router have only one parent."""
    router = Router(name="common")
    router.message.register(handle_start, CommandStart())
    router.message.register(handle_help, Command("help"))
    return router
