"""Database models. Importing this package registers every table on `Base.metadata`."""

from app.models.base import Base
from app.models.complaint import Complaint
from app.models.game import Game, GameHistory, GameMessage, GameNotice, GameResult, GameStatus
from app.models.room import GamePlayer, GameRoom, RoomInvitation, RoomMode, RoomStatus
from app.models.user import User, UserAchievement, UserStatistics

__all__ = [
    "Base",
    "Complaint",
    "Game",
    "GameHistory",
    "GameMessage",
    "GameNotice",
    "GamePlayer",
    "GameResult",
    "GameRoom",
    "GameStatus",
    "RoomInvitation",
    "RoomMode",
    "RoomStatus",
    "User",
    "UserAchievement",
    "UserStatistics",
]
