from aiogram import Bot


async def invitation_link(bot: Bot, code: str) -> str:
    """Link that puts a user into a room.

    It opens the Mini App if the bot has one set up in @BotFather, otherwise the chat with the bot.
    """
    me = await bot.me()
    parameter = "startapp" if me.has_main_web_app else "start"
    return f"https://t.me/{me.username}?{parameter}={code}"
