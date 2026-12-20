"""Joining a room by its code. Only members of a Telegram group may join the group's room."""

from aiogram import Bot
from aiogram.exceptions import TelegramAPIError, TelegramBadRequest
from aiogram.types import ChatMemberBanned, ChatMemberLeft, ChatMemberRestricted
from sqlalchemy.ext.asyncio import AsyncSession

from app.models import User
from app.services import rooms
from app.services.errors import RoomError, RoomErrorCode

TELEGRAM_TIMEOUT = 5
# Telegram's answers about someone who has never been in the group.
_STRANGER_ERRORS = ("user not found", "member not found", "participant_id_invalid")


async def join_by_code(db: AsyncSession, bot: Bot, user: User, code: str) -> rooms.JoinedRoom:
    room = await rooms.find_room(db, code)
    # Asked before anything is locked, because Telegram may be slow.
    if room.telegram_chat_id and not await rooms.is_seated(db, room, user.id):
        await _check_group_member(bot, room.telegram_chat_id, user.telegram_id)
    return await rooms.join_room(db, user.id, code)


async def _check_group_member(bot: Bot, chat_id: int, telegram_id: int) -> None:
    try:
        member = await bot.get_chat_member(chat_id, telegram_id, request_timeout=TELEGRAM_TIMEOUT)
    except TelegramAPIError as error:
        is_stranger = isinstance(error, TelegramBadRequest) and any(
            answer in error.message.lower() for answer in _STRANGER_ERRORS
        )
        code = RoomErrorCode.NOT_GROUP_MEMBER if is_stranger else RoomErrorCode.MEMBERSHIP_UNKNOWN
        raise RoomError(code) from error
    if isinstance(member, ChatMemberLeft | ChatMemberBanned) or (
        isinstance(member, ChatMemberRestricted) and not member.is_member
    ):
        raise RoomError(RoomErrorCode.NOT_GROUP_MEMBER)
