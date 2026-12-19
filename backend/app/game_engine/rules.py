"""Rule constants, rule errors and the matching rule."""

from enum import StrEnum

from app.game_engine.cards import Card, Color, Value

MIN_PLAYERS = 2
MAX_PLAYERS = 10
HAND_SIZE = 7
UNO_PENALTY = 2
FAILED_CHALLENGE_PENALTY = 6
# How long to wait for a decision before calling `UnoGame.timeout`. The engine has no clock.
TURN_SECONDS = 30


class ErrorCode(StrEnum):
    UNKNOWN_PLAYER = "unknown_player"
    GAME_FINISHED = "game_finished"
    NOT_YOUR_TURN = "not_your_turn"
    WRONG_PHASE = "wrong_phase"
    CARD_NOT_IN_HAND = "card_not_in_hand"
    CARD_NOT_PLAYABLE = "card_not_playable"
    ONLY_DRAWN_CARD = "only_drawn_card"
    COLOR_NOT_ALLOWED = "color_not_allowed"
    CANNOT_CALL_UNO = "cannot_call_uno"
    NOBODY_TO_CATCH = "nobody_to_catch"


class GameRuleError(Exception):
    """An action the rules forbid. The game state is unchanged."""

    def __init__(self, code: ErrorCode) -> None:
        super().__init__(code.value)
        self.code = code


def is_playable(card: Card, color: Color | None, value: Value) -> bool:
    """Whether a card fits the color in play or the value of the top card."""
    return card.is_wild or card.color == color or card.value == value
