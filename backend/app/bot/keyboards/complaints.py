from aiogram.types import KeyboardButton, ReplyKeyboardMarkup

from app.bot import texts


def _button(text: str) -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(
        keyboard=[[KeyboardButton(text=text)]], resize_keyboard=True, is_persistent=True
    )


def menu() -> ReplyKeyboardMarkup:
    """Always under the text field of a private chat."""
    buttons = [KeyboardButton(text=texts.COMPLAINT_BUTTON), KeyboardButton(text=texts.RULES_BUTTON)]
    return ReplyKeyboardMarkup(keyboard=[buttons], resize_keyboard=True, is_persistent=True)


def cancel() -> ReplyKeyboardMarkup:
    return _button(texts.CANCEL_BUTTON)
