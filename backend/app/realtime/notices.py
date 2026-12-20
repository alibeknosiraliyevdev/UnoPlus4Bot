"""Telling players in Telegram that a game began or ended.

Services leave a notice in the transaction that starts or ends a game. Any API process may take it,
and it is deleted before the messages are sent, so nobody gets a message twice.
"""

import asyncio
import logging
from typing import Never

from aiogram import Bot
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.bot import texts
from app.bot.keyboards.rooms import link_button
from app.bot.services.links import invitation_link
from app.bot.services.notifications import notify
from app.database import Sessions
from app.models import (
    Game,
    GameHistory,
    GameNotice,
    GameResult,
    GameRoom,
    GameStatus,
    RoomStatus,
    User,
)
from app.repositories.rooms import get_code

logger = logging.getLogger(__name__)

PAUSE_SECONDS = 1


async def run_notices(sessions: Sessions, bot: Bot) -> Never:
    while True:
        try:
            while await send_next_notice(sessions, bot):
                pass
        except Exception as error:
            # Most likely the database is away for a moment.
            logger.warning("Could not send a notice: %s", type(error).__name__)
        await asyncio.sleep(PAUSE_SECONDS)


async def send_next_notice(sessions: Sessions, bot: Bot) -> bool:
    """Return False if there was none."""
    oldest = (
        select(GameNotice.game_id)
        .order_by(GameNotice.id)
        .limit(1)
        .with_for_update(skip_locked=True)
        .scalar_subquery()
    )
    # All notices of that game: if it has already ended, its start is no longer news.
    take = delete(GameNotice).where(GameNotice.game_id == oldest).returning(GameNotice.game_id)
    async with sessions.begin() as db:
        game_id = (await db.scalars(take)).first()
        if game_id is None:
            return False
        game = await db.get_one(Game, game_id)
        room = await db.get_one(GameRoom, game.room_id)
        code = await get_code(db, room)
        players = await _get_players(db, game)
        standings = await _get_standings(db, game)
        starter = await db.scalar(
            select(GameHistory.user_id).where(
                GameHistory.game_id == game_id, GameHistory.sequence == 0
            )
        )

    keyboard = None
    match game.status:
        case GameStatus.ACTIVE:
            text = texts.game_started(players)
            keyboard = link_button(texts.PLAY_BUTTON, await invitation_link(bot, code))
            # They are looking at the table.
            receivers = [user for user in players if user.id != starter]
        case GameStatus.FINISHED:
            can_replay = room.status is not RoomStatus.CLOSED
            text = texts.game_finished(standings, can_replay)
            if can_replay:
                link = await invitation_link(bot, code)
                keyboard = link_button(texts.PLAY_AGAIN_BUTTON, link)
            receivers = [user for user, _ in standings]
        case GameStatus.ABORTED:
            text = texts.GAME_ABORTED
            receivers = players
    chats = [room.telegram_chat_id] if room.telegram_chat_id else [u.telegram_id for u in receivers]
    for chat_id in chats:
        await notify(bot, chat_id, text, keyboard)
    return True


async def _get_players(db: AsyncSession, game: Game) -> list[User]:
    ids: list[int] = game.snapshot["players"]
    users = {user.id: user for user in await db.scalars(select(User).where(User.id.in_(ids)))}
    return [users[player] for player in ids]


async def _get_standings(db: AsyncSession, game: Game) -> list[tuple[User, GameResult]]:
    query = (
        select(User, GameResult)
        .join(GameResult, GameResult.user_id == User.id)
        .where(GameResult.game_id == game.id)
        .order_by(GameResult.placement)
    )
    return [(user, result) for user, result in await db.execute(query)]
