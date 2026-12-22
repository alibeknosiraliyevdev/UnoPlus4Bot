"""What a newcomer gets."""

from aiogram.types import Message

from app.bot import texts
from app.bot.keyboards import complaints as keyboards
from app.database import Sessions
from app.models import User
from app.repositories.users import mark_rules_sent


async def send_rules_once(message: Message, user: User, sessions: Sessions) -> None:
    """Send the rules the first time the user starts the bot, in a private chat."""
    if message.chat.type != "private":
        return
    async with sessions.begin() as db:
        is_first = await mark_rules_sent(db, user.id)
    if is_first:
        await message.answer(texts.RULES, reply_markup=keyboards.menu())
