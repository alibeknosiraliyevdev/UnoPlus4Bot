from aiogram.types import KeyboardButton, ReplyKeyboardMarkup

from app.bot import texts


def _button(text: str) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=text)]], resize_keyboard=True, is_persistent=True
    )


def menu() -> ReplyKeyboardMarkup:
    """Always under the text field of a private chat."""
    return _button(texts.COMPLAINT_BUTTON)


def cancel() -> ReplyKeyboardMarkup:
    return _button(texts.CANCEL_BUTTON)
