from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
    WebAppInfo,
)

from app.bot import texts


def people(web_app_url: str | None) -> InlineKeyboardMarkup | None:
    """Opens the list of users in the Mini App."""
    if web_app_url is None:
        return None
    app = WebAppInfo(url=f"{web_app_url.rstrip('/')}/?screen=users")
    button = InlineKeyboardButton(text=texts.PEOPLE_BUTTON, web_app=app)
    return InlineKeyboardMarkup(inline_keyboard=[[button]])


def confirm() -> ReplyKeyboardMarkup:
    buttons = [[KeyboardButton(text=texts.SEND_BUTTON)], [KeyboardButton(text=texts.CANCEL_BUTTON)]]
    return ReplyKeyboardMarkup(keyboard=buttons, resize_keyboard=True, is_persistent=True)
