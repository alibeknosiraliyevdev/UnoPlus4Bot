from urllib.parse import quote

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, WebAppInfo

from app.bot import texts


def link_button(text: str, url: str) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=text, url=url)]])


def play(web_app_url: str | None) -> InlineKeyboardMarkup | None:
    """Opens the Mini App. Telegram allows such buttons only in private chats."""
    if web_app_url is None:
        return None
    button = InlineKeyboardButton(text=texts.PLAY_BUTTON, web_app=WebAppInfo(url=web_app_url))
    return InlineKeyboardMarkup(inline_keyboard=[[button]])


def share(link: str, web_app_url: str | None) -> InlineKeyboardMarkup:
    """Opens Telegram's chat picker with the invitation. Below it is the button to play."""
    url = f"https://t.me/share/url?url={quote(link, safe='')}&text={quote(texts.INVITATION)}"
    rows = link_button(texts.SHARE_BUTTON, url).inline_keyboard
    if app := play(web_app_url):
        rows = [*rows, *app.inline_keyboard]
    return InlineKeyboardMarkup(inline_keyboard=rows)


def join(link: str) -> InlineKeyboardMarkup:
    return link_button(texts.JOIN_BUTTON, link)
