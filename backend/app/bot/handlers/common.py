"""Greeting and help."""

from aiogram import Router
from aiogram.enums import ChatType
from aiogram.filters import Command, CommandStart
from aiogram.types import Message, ReplyKeyboardMarkup

from app.bot import texts
from app.bot.handlers.complaints import is_admin
from app.bot.keyboards import complaints as keyboards


def _menu(message: Message) -> ReplyKeyboardMarkup | None:
    return keyboards.menu() if message.chat.type == ChatType.PRIVATE else None


async def handle_start(message: Message) -> None:
    await message.answer(texts.START, reply_markup=_menu(message))


async def handle_help(message: Message, admin_id: int | None) -> None:
    menu = _menu(message)
    text = texts.HELP + texts.ADMIN_HELP if menu and is_admin(message, admin_id) else texts.HELP
    await message.answer(text, reply_markup=menu)


def create_router() -> Router:
    """Return a new router: aiogram lets a router have only one parent."""
    router = Router(name="common")
    router.message.register(handle_start, CommandStart())
    router.message.register(handle_help, Command("help"))
    return router
