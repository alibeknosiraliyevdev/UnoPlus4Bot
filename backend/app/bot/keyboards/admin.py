from aiogram.types import KeyboardButton, ReplyKeyboardMarkup

from app.bot import texts


def confirm() -> ReplyKeyboardMarkup:
    buttons = [[KeyboardButton(text=texts.SEND_BUTTON)], [KeyboardButton(text=texts.CANCEL_BUTTON)]]
    return ReplyKeyboardMarkup(keyboard=buttons, resize_keyboard=True, is_persistent=True)
