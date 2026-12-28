from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    KeyboardButton,
    ReplyKeyboardMarkup,
    WebAppInfo,
)

from app.bot import texts


def _screen(name: str, text: str, web_app_url: str | None) -> InlineKeyboardMarkup | None:
    """Opens one of the admin's screens in the Mini App."""
    if web_app_url is None:
        return None
    app = WebAppInfo(url=f"{web_app_url.rstrip('/')}/?screen={name}")
    button = InlineKeyboardButton(text=text, web_app=app)
    return InlineKeyboardMarkup(inline_keyboard=[[button]])


def people(web_app_url: str | None) -> InlineKeyboardMarkup | None:
    return _screen("users", texts.PEOPLE_BUTTON, web_app_url)


def stats(web_app_url: str | None) -> InlineKeyboardMarkup | None:
    return _screen("stats", texts.STATS_BUTTON, web_app_url)


def confirm() -> ReplyKeyboardMarkup:
    buttons = [[KeyboardButton(text=texts.SEND_BUTTON)], [KeyboardButton(text=texts.CANCEL_BUTTON)]]
    return ReplyKeyboardMarkup(keyboard=buttons, resize_keyboard=True, is_persistent=True)
