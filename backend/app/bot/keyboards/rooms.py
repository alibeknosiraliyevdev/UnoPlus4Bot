from urllib.parse import quote

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from app.bot import texts


def _link_button(text: str, url: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=text, url=url)]])


def share(link: str) -> InlineKeyboardMarkup:
    """Opens Telegram's chat picker with the invitation."""
    url = f"https://t.me/share/url?url={quote(link, safe='')}&text={quote(texts.INVITATION)}"
    return _link_button(texts.SHARE_BUTTON, url)


def join(link: str) -> InlineKeyboardMarkup:
    return _link_button(texts.JOIN_BUTTON, link)
