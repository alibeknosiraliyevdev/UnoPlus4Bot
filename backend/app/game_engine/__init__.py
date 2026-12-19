"""Classic UNO rules in pure Python.

This package must not import FastAPI, aiogram, SQLAlchemy, Redis or other parts of `app`.
"""

from app.game_engine.cards import Card, Color, Value
from app.game_engine.events import Event, EventType
from app.game_engine.game_manager import Phase, PlayerView, UnoGame
from app.game_engine.rules import MAX_PLAYERS, MIN_PLAYERS, TURN_SECONDS, ErrorCode, GameRuleError
from app.game_engine.scoring import PlayerResult

__all__ = [
    "MAX_PLAYERS",
    "MIN_PLAYERS",
    "TURN_SECONDS",
    "Card",
    "Color",
    "ErrorCode",
    "Event",
    "EventType",
    "GameRuleError",
    "Phase",
    "PlayerResult",
    "PlayerView",
    "UnoGame",
    "Value",
]
