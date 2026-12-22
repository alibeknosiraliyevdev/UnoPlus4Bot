"""Opening and joining rooms."""

from aiogram import Bot, F, Router
from aiogram.enums import ChatType
from aiogram.filters import Command, CommandObject, CommandStart
from aiogram.types import Message

from app.bot import texts
from app.bot.keyboards import rooms as keyboards
from app.bot.services.links import invitation_link
from app.bot.services.membership import join_by_code
from app.bot.services.notifications import notify_player_joined
from app.bot.services.welcome import send_rules_once
from app.database import Sessions
from app.models import User
from app.repositories.rooms import move_group_rooms
from app.services import rooms
from app.services.errors import RoomError


async def handle_private_uno(
    message: Message, bot: Bot, user: User, sessions: Sessions, web_app_url: str | None
) -> None:
    async with sessions.begin() as db:
        info = await rooms.open_private_room(db, user.id)
    link = await invitation_link(bot, info.code)
    keyboard = keyboards.share(link, web_app_url)
    await message.answer(texts.private_room(info, link), reply_markup=keyboard)


async def handle_group_uno(message: Message, bot: Bot, user: User, sessions: Sessions) -> None:
    async with sessions.begin() as db:
        info = await rooms.open_group_room(db, user.id, message.chat.id)
    link = await invitation_link(bot, info.code)
    await message.answer(texts.group_room(info), reply_markup=keyboards.join(link))


async def handle_invitation(
    message: Message,
    command: CommandObject,
    bot: Bot,
    user: User,
    sessions: Sessions,
    web_app_url: str | None,
) -> None:
    """The user followed an invitation link to the chat with the bot."""
    try:
        async with sessions.begin() as db:
            info = await join_by_code(db, bot, user, command.args or "")
            owner = await db.get_one(User, info.room.owner_id)
    except RoomError as error:
        await message.answer(texts.JOIN_ERRORS[error.code])
        return
    keyboard = keyboards.play(web_app_url)
    await message.answer(texts.joined(info, info.is_new), reply_markup=keyboard)
    await send_rules_once(message, user, sessions)
    if info.is_new:
        await notify_player_joined(bot, info, user, owner)


async def handle_group_upgrade(message: Message, sessions: Sessions) -> None:
    """Telegram gives a group a new ID when it becomes a supergroup."""
    assert message.migrate_to_chat_id
    async with sessions.begin() as db:
        await move_group_rooms(db, message.chat.id, message.migrate_to_chat_id)


def create_router() -> Router:
    router = Router(name="rooms")
    private = F.chat.type == ChatType.PRIVATE
    group = F.chat.type.in_({ChatType.GROUP, ChatType.SUPERGROUP})
    router.message.register(handle_invitation, CommandStart(deep_link=True), private)
    router.message.register(handle_private_uno, Command("uno"), private)
    router.message.register(handle_group_uno, Command("uno"), group)
    return router


def create_service_router() -> Router:
    """For messages from Telegram itself, which have no player as their sender."""
    router = Router(name="service")
    router.message.register(handle_group_upgrade, F.migrate_to_chat_id)
    return router
