"""What only the admin can do: see how many people play and who, and write to all of them."""

from aiogram import Bot, F, Router
from aiogram.dispatcher.event.bases import SkipHandler
from aiogram.enums import ChatType
from aiogram.filters import Command, StateFilter
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import Message

from app.bot import texts
from app.bot.handlers.complaints import is_admin
from app.bot.keyboards import admin as keyboards
from app.bot.keyboards import complaints as menu_keyboards
from app.bot.services.broadcast import send_to_everyone
from app.database import Sessions
from app.repositories.users import get_telegram_ids
from app.services.activity import get_report
from app.services.audience import count_audience


class Broadcasting(StatesGroup):
    writing = State()
    confirming = State()


def _is_command(message: Message) -> bool:
    return (message.text or "").startswith("/")


def _is_not_command(message: Message) -> bool:
    return not _is_command(message)


async def handle_stats(message: Message, sessions: Sessions, web_app_url: str | None) -> None:
    async with sessions() as db:
        report = await get_report(db)
    keyboard = keyboards.stats(web_app_url)
    await message.answer(
        texts.activity_report(report, with_days=keyboard is None), reply_markup=keyboard
    )


async def handle_users(message: Message, sessions: Sessions, web_app_url: str | None) -> None:
    async with sessions() as db:
        counts = await count_audience(db)
    await message.answer(texts.audience(counts), reply_markup=keyboards.people(web_app_url))


async def handle_broadcast(message: Message, state: FSMContext) -> None:
    await state.set_state(Broadcasting.writing)
    await message.answer(texts.WRITE_BROADCAST, reply_markup=menu_keyboards.cancel())


async def handle_other_command(_: Message, state: FSMContext) -> None:
    """The admin changed their mind. The command itself is handled as usual."""
    await state.clear()
    raise SkipHandler


async def _recipients(sessions: Sessions, admin_id: int | None) -> list[int]:
    async with sessions() as db:
        return await get_telegram_ids(db, without=admin_id)


async def handle_draft(
    message: Message, state: FSMContext, sessions: Sessions, admin_id: int | None
) -> None:
    """Any message can go out: text, a photo, a video. The last one written is sent."""
    count = len(await _recipients(sessions, admin_id))
    if not count:
        await state.clear()
        await message.answer(texts.NO_RECIPIENTS, reply_markup=menu_keyboards.menu())
        return
    await state.set_state(Broadcasting.confirming)
    await state.update_data(message_id=message.message_id)
    await message.reply(texts.confirm_broadcast(count), reply_markup=keyboards.confirm())


async def handle_send(
    message: Message, bot: Bot, state: FSMContext, sessions: Sessions, admin_id: int | None
) -> None:
    message_id: int = (await state.get_data())["message_id"]
    await state.clear()
    chat_ids = await _recipients(sessions, admin_id)
    await message.answer(texts.BROADCAST_STARTED, reply_markup=menu_keyboards.menu())
    delivery = await send_to_everyone(bot, chat_ids, message.chat.id, message_id)
    await message.answer(texts.broadcast_done(delivery.sent, delivery.failed))


def create_router() -> Router:
    router = Router(name="admin")
    private = F.chat.type == ChatType.PRIVATE
    broadcasting = StateFilter(Broadcasting.writing, Broadcasting.confirming)
    confirming = StateFilter(Broadcasting.confirming)
    message = router.message
    message.register(handle_other_command, broadcasting, _is_command, private)
    message.register(handle_stats, Command("stats"), is_admin, private)
    message.register(handle_users, Command("users"), is_admin, private)
    message.register(handle_broadcast, Command("broadcast"), is_admin, private)
    message.register(handle_send, confirming, F.text == texts.SEND_BUTTON, private)
    message.register(handle_draft, broadcasting, _is_not_command, private)
    return router
