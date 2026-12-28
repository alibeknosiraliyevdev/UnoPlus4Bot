"""Database models. Importing this package registers every table on `Base.metadata`."""

from app.models.base import Base
from app.models.complaint import Complaint
from app.models.game import (
    Game,
    GameHistory,
    GameMessage,
    GameNotice,
    GameResult,
    GameStatus,
    RemovalVote,
)
from app.models.report import DailyBackup, DailyReport
from app.models.room import (
    GamePlayer,
    GameRoom,
    RoomInvitation,
    RoomMessage,
    RoomMode,
    RoomStatus,
)
from app.models.user import User, UserAchievement, UserActivity, UserStatistics

__all__ = [
    "Base",
    "Complaint",
    "DailyBackup",
    "DailyReport",
    "Game",
    "GameHistory",
    "GameMessage",
    "GameNotice",
    "GamePlayer",
    "GameResult",
    "GameRoom",
    "GameStatus",
    "RemovalVote",
    "RoomInvitation",
    "RoomMessage",
    "RoomMode",
    "RoomStatus",
    "User",
    "UserAchievement",
    "UserActivity",
    "UserStatistics",
]
