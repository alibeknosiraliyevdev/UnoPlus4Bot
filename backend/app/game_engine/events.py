"""What happened in a game. Events hold only public facts, so anyone may see them."""

from dataclasses import dataclass, field
from enum import StrEnum
from typing import Any


class EventType(StrEnum):
    STARTED = "started"
    PLAYED = "played"
    COLOR_CHOSEN = "color_chosen"
    DREW = "drew"
    PASSED = "passed"
    SKIPPED = "skipped"
    REVERSED = "reversed"
    UNO_CALLED = "uno_called"
    UNO_CAUGHT = "uno_caught"
    TIMED_OUT = "timed_out"
    WENT_OUT = "went_out"  # played the last card; the others go on
    LEFT = "left"
    FINISHED = "finished"


@dataclass(frozen=True, slots=True)
class Event:
    type: EventType
    player: int
    data: dict[str, Any] = field(default_factory=dict)
