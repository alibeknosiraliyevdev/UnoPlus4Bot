"""Cards, colors and values."""

from dataclasses import dataclass
from enum import StrEnum


class Color(StrEnum):
    RED = "red"
    BLUE = "blue"
    GREEN = "green"
    YELLOW = "yellow"


class Value(StrEnum):
    ZERO = "0"
    ONE = "1"
    TWO = "2"
    THREE = "3"
    FOUR = "4"
    FIVE = "5"
    SIX = "6"
    SEVEN = "7"
    EIGHT = "8"
    NINE = "9"
    SKIP = "skip"
    REVERSE = "reverse"
    DRAW_TWO = "draw_two"
    WILD = "wild"
    WILD_DRAW_FOUR = "wild_draw_four"


WILD_VALUES = frozenset({Value.WILD, Value.WILD_DRAW_FOUR})


@dataclass(frozen=True, slots=True)
class Card:
    """One physical card. The ID tells identical cards apart."""

    id: int
    value: Value
    color: Color | None  # None for wild cards

    @property
    def is_wild(self) -> bool:
        return self.value in WILD_VALUES
