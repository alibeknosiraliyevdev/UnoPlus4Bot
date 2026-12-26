"""/mictest opens a page that checks whether voice chat can work on this phone.

For trying things out before voice chat is built: it is in no menu, and goes away afterwards
together with `frontend/mic-test.html`. Anyone who knows the command can use it, so that friends
with other phones can try too.
"""

from aiogram import F, Router
from aiogram.enums import ChatType
from aiogram.filters import Command
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message, WebAppInfo

TEXT = (
    "Mikrofon sinovi: ovozli chat telefoningizda ishlaydimi, shuni tekshiradi. "
    "Tugmani bosing va ekrandagi qadamlarni bajaring."
)


async def handle_mic_test(message: Message, web_app_url: str | None) -> None:
    if web_app_url is None:
        await message.answer("WEB_APP_URL kiritilmagan, sinov sahifasini ochib bo'lmaydi.")
        return
    page = WebAppInfo(url=f"{web_app_url.rstrip('/')}/mic-test.html")
    button = InlineKeyboardButton(text="Sinovni ochish", web_app=page)
    await message.answer(TEXT, reply_markup=InlineKeyboardMarkup(inline_keyboard=[[button]]))


def create_router() -> Router:
    router = Router(name="mic_test")
    router.message.register(handle_mic_test, Command("mictest"), F.chat.type == ChatType.PRIVATE)
    return router
