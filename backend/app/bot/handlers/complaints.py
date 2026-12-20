"""Complaints: players write them, the admin reads them."""

from aiogram import Bot, F, Router
from aiogram.dispatcher.event.bases import SkipHandler
from aiogram.enums import ChatType
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message

from app.bot import texts
from app.bot.keyboards import complaints as keyboards
from app.bot.services.notifications import notify_admin
from app.database import Sessions
from app.models import User
from app.services.complaints import (
    MAX_COMPLAINT_LENGTH,
    TooManyComplaintsError,
    get_latest_complaints,
    save_complaint,
)


class Complaining(StatesGroup):
    writing = State()


def is_admin(message: Message, admin_id: int | None) -> bool:
    return message.from_user is not None and message.from_user.id == admin_id


async def handle_complaint_button(message: Message, state: FSMContext) -> None:
    await state.set_state(Complaining.writing)
    await message.answer(texts.WRITE_COMPLAINT, reply_markup=keyboards.cancel())


async def handle_group_complaint(message: Message) -> None:
    await message.answer(texts.COMPLAIN_IN_PRIVATE)


async def handle_cancel(message: Message, state: FSMContext) -> None:
    await state.clear()
    await message.answer(texts.COMPLAINT_CANCELLED, reply_markup=keyboards.menu())


async def handle_other_command(_: Message, state: FSMContext) -> None:
    """The user changed their mind. The command itself is handled as usual."""
    await state.clear()
    raise SkipHandler


async def handle_complaint(
    message: Message,
    bot: Bot,
    user: User,
    sessions: Sessions,
    state: FSMContext,
    admin_id: int | None,
) -> None:
    text = (message.text or "").strip()
    if not text:
        await message.answer(texts.COMPLAINT_NOT_TEXT)
        return
    if len(text) > MAX_COMPLAINT_LENGTH:
        await message.answer(texts.COMPLAINT_TOO_LONG)
        return
    await state.clear()
    try:
        async with sessions.begin() as db:
            complaint = await save_complaint(db, user.id, text)
    except TooManyComplaintsError:
        await message.answer(texts.TOO_MANY_COMPLAINTS, reply_markup=keyboards.menu())
        return
    await message.answer(texts.COMPLAINT_ACCEPTED, reply_markup=keyboards.menu())
    await notify_admin(bot, admin_id, complaint, user)


async def handle_list(message: Message, sessions: Sessions) -> None:
    async with sessions() as db:
        rows = await get_latest_complaints(db)
    for complaint, user in rows:
        await message.answer(texts.complaint(complaint, user))
    if not rows:
        await message.answer(texts.NO_COMPLAINTS)


def create_router() -> Router:
    router = Router(name="complaints")
    private = F.chat.type == ChatType.PRIVATE
    writing = StateFilter(Complaining.writing)
    message = router.message
    message.register(handle_group_complaint, Command("complaint"), ~private)
    message.register(handle_complaint_button, Command("complaint"), private)
    message.register(handle_complaint_button, F.text == texts.COMPLAINT_BUTTON, private)
    message.register(handle_cancel, F.text == texts.CANCEL_BUTTON, private)
    is_command = F.text.startswith("/")
    message.register(handle_other_command, writing, is_command, private)
    message.register(handle_complaint, writing, ~is_command, private)
    message.register(handle_list, Command("complaints"), is_admin, private)
    return router
