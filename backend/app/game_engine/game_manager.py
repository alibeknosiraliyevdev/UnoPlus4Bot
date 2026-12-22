"""The state of one game and every action that changes it."""

from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field
from enum import StrEnum
from random import Random, SystemRandom
from typing import Any, Self

from app.game_engine.cards import Card, Color, Value
from app.game_engine.deck import DECK
from app.game_engine.events import Event, EventType
from app.game_engine.rules import (
    HAND_SIZE,
    MAX_PLAYERS,
    MIN_PLAYERS,
    UNO_PENALTY,
    ErrorCode,
    GameRuleError,
    is_playable,
)
from app.game_engine.scoring import (
    SCORING_PLACES,
    PlayerResult,
    hand_points,
    place_score,
    standings,
)
from app.game_engine.turn_manager import seat_after


class Phase(StrEnum):
    """What the game is waiting for the current player to do."""

    PLAY = "play"  # play a card or draw
    AFTER_DRAW = "after_draw"  # play the card just drawn, or pass
    CHOOSE_COLOR = "choose_color"
    FINISHED = "finished"


@dataclass(frozen=True, slots=True)
class PlayerView:
    """What one player may know about the game."""

    players: list[int]
    finished: list[int]
    card_counts: dict[int, int]
    hand: list[Card]
    playable_card_ids: list[int]
    top_card: Card
    color: Color | None
    draw_pile_count: int
    current_player: int
    direction: int
    phase: Phase
    decision: int
    uno_pending: int | None
    pending_draw: int


@dataclass(slots=True)
class UnoGame:
    """One round of UNO. Actions return events, or raise GameRuleError and change nothing.

    Players without cards are out. The others go on until only one of them still has cards.

    The whole state is secret: send clients `view_for` and events, never `to_dict`.
    """

    players: list[int]  # everyone at the table, also those without cards
    hands: dict[int, list[Card]]
    draw_pile: list[Card]  # the next card is last
    discard_pile: list[Card]  # the top card is last
    color: Color | None  # color in play; None until a wild card's color is chosen
    seat: int  # index of the current player
    direction: int = 1
    phase: Phase = Phase.PLAY
    # Grows whenever the game starts waiting for a new decision, so a timer can tell whether the
    # decision it was started for is still open.
    decision: int = 0
    drawn_card: Card | None = None
    # The current player announced UNO before playing their second-to-last card.
    uno_called: bool = False
    # Has one card, did not call UNO and can be caught until the next turn starts.
    uno_pending: int | None = None
    # Cards from draw cards played on one another: the current player adds one or draws them.
    pending_draw: int = 0
    # Players in the order of their places. The last one is added when the game ends.
    finished: list[int] = field(default_factory=list)
    # Points of those who scored, in the order of `finished`.
    scores: list[int] = field(default_factory=list)
    left: list[int] = field(default_factory=list)  # players who left while they had cards, in order
    rng: Random = field(default_factory=SystemRandom, repr=False, compare=False)

    # Starting a game

    @classmethod
    def start(cls, players: Sequence[int], rng: Random | None = None) -> tuple[Self, list[Event]]:
        """Shuffle, pick a dealer and deal. Players are listed in seating order."""
        rng = rng or SystemRandom()
        if not MIN_PLAYERS <= len(players) <= MAX_PLAYERS:
            raise ValueError(f"a game needs {MIN_PLAYERS} to {MAX_PLAYERS} players")
        if len(set(players)) != len(players):
            raise ValueError("players must be unique")
        deck = list(DECK)
        rng.shuffle(deck)
        return cls.deal(players, deck, rng.randrange(len(players)), rng)

    @classmethod
    def deal(
        cls, players: Sequence[int], deck: Sequence[Card], dealer: int, rng: Random
    ) -> tuple[Self, list[Event]]:
        """Deal from the end of an already shuffled deck. `dealer` is a seat."""
        pile = list(deck)
        hands = {player: [pile.pop() for _ in range(HAND_SIZE)] for player in players}
        while pile[-1].value is Value.WILD_DRAW_FOUR:
            rng.shuffle(pile)
        top = pile.pop()
        game = cls(
            players=list(players),
            hands=hands,
            draw_pile=pile,
            discard_pile=[top],
            color=top.color,
            seat=dealer,
            rng=rng,
        )
        started = Event(EventType.STARTED, players[dealer], {"card_id": top.id})
        return game, [started, *game._apply_first_card(top)]

    def _apply_first_card(self, top: Card) -> list[Event]:
        """The first card acts as if the dealer had played it."""
        if top.value is Value.WILD:
            self._advance()
            self.phase = Phase.CHOOSE_COLOR
            return []
        if top.value is Value.REVERSE and len(self.players) > 2:
            # The dealer goes first, and play continues the other way.
            self.direction = -1
            return [Event(EventType.REVERSED, self.current_player)]
        return self._apply_effect(top)

    # Reading the state

    @property
    def current_player(self) -> int:
        return self.players[self.seat]

    @property
    def top_card(self) -> Card:
        return self.discard_pile[-1]

    @property
    def winner(self) -> int | None:
        """The first player who got rid of all cards. The others may still be playing."""
        return self.finished[0] if self.finished else None

    @property
    def active_players(self) -> list[int]:
        """Those who still have cards to get rid of, in seating order."""
        return [player for player in self.players if player not in self.finished]

    def results(self) -> list[PlayerResult]:
        """Final standings, winner first."""
        if self.phase is not Phase.FINISHED:
            raise ValueError("the game is not finished")
        return standings(self.finished, self.scores, self.left)

    def view_for(self, player: int) -> PlayerView:
        self._require_player(player)
        return PlayerView(
            players=list(self.players),
            finished=list(self.finished),
            card_counts={other: len(hand) for other, hand in self.hands.items()},
            hand=list(self.hands[player]),
            playable_card_ids=[card.id for card in self._playable_cards(player)],
            top_card=self.top_card,
            color=self.color,
            draw_pile_count=len(self.draw_pile),
            current_player=self.current_player,
            direction=self.direction,
            phase=self.phase,
            decision=self.decision,
            uno_pending=self.uno_pending,
            pending_draw=self.pending_draw,
        )

    def _playable_cards(self, player: int) -> list[Card]:
        if player != self.current_player:
            return []
        if self.phase is Phase.AFTER_DRAW and self.drawn_card:
            return [self.drawn_card]
        if self.phase is Phase.PLAY:
            return [card for card in self.hands[player] if self._fits(card)]
        return []

    def _fits(self, card: Card) -> bool:
        if self.pending_draw:
            # Wild Draw Four goes on either draw card, Draw Two only on another Draw Two.
            if self.top_card.value is Value.DRAW_TWO:
                return card.value in (Value.DRAW_TWO, Value.WILD_DRAW_FOUR)
            return card.value is Value.WILD_DRAW_FOUR
        return is_playable(card, self.color, self.top_card.value)

    # Actions

    def play(self, player: int, card_id: int, color: Color | None = None) -> list[Event]:
        """Play a card. A wild card's color can be given now or with `choose_color`."""
        self._require_turn(player, Phase.PLAY, Phase.AFTER_DRAW)
        hand = self.hands[player]
        card = next((card for card in hand if card.id == card_id), None)
        if card is None:
            raise GameRuleError(ErrorCode.CARD_NOT_IN_HAND)
        if self.phase is Phase.AFTER_DRAW and card != self.drawn_card:
            raise GameRuleError(ErrorCode.ONLY_DRAWN_CARD)
        if not self._fits(card):
            raise GameRuleError(ErrorCode.CARD_NOT_PLAYABLE)
        if color is not None and not card.is_wild:
            raise GameRuleError(ErrorCode.COLOR_NOT_ALLOWED)

        hand.remove(card)
        self.discard_pile.append(card)
        self.uno_pending = player if len(hand) == 1 and not self.uno_called else None
        self.color = card.color
        events = [Event(EventType.PLAYED, player, {"card_id": card.id})]
        if not hand:
            if len(self.active_players) == 2:
                return events + self._finish(card)
            events += self._go_out(player)
        if not card.is_wild:
            return events + self._apply_effect(card)
        self._wait_for(Phase.CHOOSE_COLOR)
        return events if color is None else events + self.choose_color(player, color)

    def choose_color(self, player: int, color: Color) -> list[Event]:
        self._require_turn(player, Phase.CHOOSE_COLOR)
        self.color = color
        events = [Event(EventType.COLOR_CHOSEN, player, {"color": color.value})]
        if len(self.discard_pile) == 1:
            # The first card of the game: this player chooses and then takes a normal turn.
            self._wait_for(Phase.PLAY)
            return events
        return events + self._apply_effect(self.top_card)

    def draw(self, player: int) -> list[Event]:
        """Draw one card. If it fits, the player may play it; otherwise the turn ends.

        After draw cards the player instead draws all their cards and loses the turn.
        """
        self._require_turn(player, Phase.PLAY)
        self.uno_pending = None
        self.uno_called = False
        if self.pending_draw:
            count, self.pending_draw = self.pending_draw, 0
            return self._draw_and_lose_turn(player, count)
        events = self._give_cards(player, 1)
        drawn = self.hands[player][-1]
        if events[0].data["count"] and self._fits(drawn):
            self.drawn_card = drawn
            self._wait_for(Phase.AFTER_DRAW)
        else:
            self._end_turn()
        return events

    def pass_turn(self, player: int) -> list[Event]:
        """Keep the card just drawn."""
        self._require_turn(player, Phase.AFTER_DRAW)
        self._end_turn()
        return [Event(EventType.PASSED, player)]

    def call_uno(self, player: int) -> list[Event]:
        """Announce one card left: before playing the second-to-last card, or right after it."""
        self._require_player(player)
        if self.uno_pending == player:
            self.uno_pending = None
        elif (
            player == self.current_player
            and self.phase in (Phase.PLAY, Phase.AFTER_DRAW)
            and len(self.hands[player]) == 2
            and not self.uno_called
        ):
            self.uno_called = True
        else:
            raise GameRuleError(ErrorCode.CANNOT_CALL_UNO)
        return [Event(EventType.UNO_CALLED, player)]

    def catch_uno(self, player: int) -> list[Event]:
        """Report the player who has one card and did not call UNO."""
        self._require_player(player)
        target = self.uno_pending
        if target is None or target == player or player in self.finished:
            raise GameRuleError(ErrorCode.NOBODY_TO_CATCH)
        self.uno_pending = None
        caught = Event(EventType.UNO_CAUGHT, target, {"by": player})
        return [caught, *self._give_cards(target, UNO_PENALTY)]

    def timeout(self) -> list[Event]:
        """Decide for a current player who did not act within TURN_SECONDS.

        They draw one card, or the cards of draw cards, and lose the turn. A color is chosen from
        their hand.
        """
        if self.phase is Phase.FINISHED:
            raise GameRuleError(ErrorCode.GAME_FINISHED)
        player = self.current_player
        timed_out = Event(EventType.TIMED_OUT, player)
        match self.phase:
            case Phase.CHOOSE_COLOR:
                return [timed_out, *self.choose_color(player, self._most_common_color(player))]
            case Phase.AFTER_DRAW:
                return [timed_out, *self.pass_turn(player)]
            case _:
                events = self.draw(player)
                if self.drawn_card:
                    events += self.pass_turn(player)
                return [timed_out, *events]

    def remove_player(self, player: int) -> list[Event]:
        """Take out a player who left. Their cards go back into the draw pile.

        A player who was already out of cards keeps their place. The game ends when only one player
        with cards remains. Draw cards aimed at a player who leaves are cancelled.
        """
        self._require_player(player)
        if self.phase is Phase.FINISHED:
            raise GameRuleError(ErrorCode.GAME_FINISHED)
        events = [Event(EventType.LEFT, player)]
        if self.phase is Phase.CHOOSE_COLOR and player == self.current_player:
            events += self.choose_color(player, self._most_common_color(player))
        was_current = player == self.current_player

        seat = self.players.index(player)
        next_player = self.players[self._next_seat()] if was_current else self.current_player
        del self.players[seat]
        self.seat = self.players.index(next_player)
        self.draw_pile += self.hands.pop(player)
        self.rng.shuffle(self.draw_pile)
        if player not in self.finished:
            self.left.append(player)
        if self.uno_pending == player:
            self.uno_pending = None
        if was_current:
            self.drawn_card = None
            self.uno_called = False
            self.pending_draw = 0

        if len(self.active_players) == 1:
            return events + self._end()
        if was_current:
            self._wait_for(Phase.PLAY)
        return events

    # Saving and loading

    def to_dict(self) -> dict[str, Any]:
        """The full secret state as JSON-compatible data."""
        return {
            "players": list(self.players),
            # A list in seating order, because JSON object keys cannot be numbers.
            "hands": [[card.id for card in self.hands[player]] for player in self.players],
            "draw_pile": [card.id for card in self.draw_pile],
            "discard_pile": [card.id for card in self.discard_pile],
            "color": self.color.value if self.color else None,
            "seat": self.seat,
            "direction": self.direction,
            "phase": self.phase.value,
            "decision": self.decision,
            "drawn_card": self.drawn_card.id if self.drawn_card else None,
            "uno_called": self.uno_called,
            "uno_pending": self.uno_pending,
            "pending_draw": self.pending_draw,
            "finished": list(self.finished),
            "scores": list(self.scores),
            "left": list(self.left),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any], rng: Random | None = None) -> Self:
        piles = [*data["hands"], data["draw_pile"], data["discard_pile"]]
        if sorted(card_id for pile in piles for card_id in pile) != list(range(len(DECK))):
            raise ValueError("saved game does not contain every card exactly once")
        drawn_card = data["drawn_card"]
        phase, pending_draw = data["phase"], data.get("pending_draw", 0)
        if phase == "challenge":
            # Saved before Wild Draw Four could be stacked, while waiting for an answer to one.
            phase, pending_draw = Phase.PLAY, 4
        hands = {
            player: [DECK[card_id] for card_id in hand]
            for player, hand in zip(data["players"], data["hands"], strict=True)
        }
        finished = list(data.get("finished", []))
        # Saved while only the winner scored.
        scores = data.get("scores", [data.get("winner_score", 0)] if finished else [])
        if data.get("winner") is not None:
            # Saved when a game ended with its first winner and the cards left ranked the others.
            points = {player: hand_points(hand) for player, hand in hands.items()}
            finished = sorted(hands, key=lambda p: (p != data["winner"], points[p]))
            scores = [sum(points.values()) - points[data["winner"]]]
        return cls(
            players=list(data["players"]),
            hands=hands,
            draw_pile=[DECK[card_id] for card_id in data["draw_pile"]],
            discard_pile=[DECK[card_id] for card_id in data["discard_pile"]],
            color=Color(data["color"]) if data["color"] else None,
            seat=data["seat"],
            direction=data["direction"],
            phase=Phase(phase),
            decision=data["decision"],
            drawn_card=None if drawn_card is None else DECK[drawn_card],
            uno_called=data["uno_called"],
            uno_pending=data["uno_pending"],
            pending_draw=pending_draw,
            finished=finished,
            scores=scores,
            left=list(data["left"]),
            rng=rng or SystemRandom(),
        )

    # Internal steps

    def _require_player(self, player: int) -> None:
        if player not in self.hands:
            raise GameRuleError(ErrorCode.UNKNOWN_PLAYER)

    def _require_turn(self, player: int, *phases: Phase) -> None:
        self._require_player(player)
        if self.phase is Phase.FINISHED:
            raise GameRuleError(ErrorCode.GAME_FINISHED)
        if player != self.current_player:
            raise GameRuleError(ErrorCode.NOT_YOUR_TURN)
        if self.phase not in phases:
            raise GameRuleError(ErrorCode.WRONG_PHASE)

    def _next_seat(self) -> int:
        """The seat of the next player who still has cards."""
        seat = seat_after(self.seat, self.direction, len(self.players))
        while self.players[seat] in self.finished:
            seat = seat_after(seat, self.direction, len(self.players))
        return seat

    def _advance(self) -> None:
        self.seat = self._next_seat()

    def _wait_for(self, phase: Phase) -> None:
        self.phase = phase
        self.decision += 1

    def _end_turn(self) -> None:
        self.drawn_card = None
        self.uno_called = False
        self._advance()
        self._wait_for(Phase.PLAY)

    def _apply_effect(self, card: Card) -> list[Event]:
        """End the turn of the player who played the card and apply it to the next one."""
        # Someone going out with this card still counts as a player.
        players = len(self.active_players) + (self.current_player in self.finished)
        if card.value is Value.REVERSE and players > 2:
            self.direction = -self.direction
            reversed_by = self.current_player
            self._end_turn()
            return [Event(EventType.REVERSED, reversed_by)]
        self._end_turn()
        match card.value:
            # With two players, Reverse acts like Skip.
            case Value.SKIP | Value.REVERSE:
                skipped = self.current_player
                self._end_turn()
                return [Event(EventType.SKIPPED, skipped)]
            case Value.DRAW_TWO:
                self.pending_draw += 2
            case Value.WILD_DRAW_FOUR:
                self.pending_draw += 4
        return []

    def _draw_and_lose_turn(self, player: int, count: int) -> list[Event]:
        events = self._give_cards(player, count)
        self._end_turn()
        return [*events, Event(EventType.SKIPPED, player)]

    def _give_cards(self, player: int, count: int) -> list[Event]:
        """Give up to `count` cards: fewer only when no cards are left outside the hands."""
        given = 0
        while given < count:
            if not self.draw_pile:
                *rest, top = self.discard_pile
                if not rest:
                    break
                self.rng.shuffle(rest)
                self.draw_pile, self.discard_pile = rest, [top]
            self.hands[player].append(self.draw_pile.pop())
            given += 1
        return [Event(EventType.DREW, player, {"count": given})]

    def _most_common_color(self, player: int) -> Color:
        counts = Counter(card.color for card in self.hands[player])
        return max(Color, key=lambda color: counts[color])

    def _go_out(self, player: int) -> list[Event]:
        """Give a player without cards their place.

        The first one wins the points in all other hands, the next ones a part of that.
        """
        if not self.finished:
            self.scores.append(sum(hand_points(hand) for hand in self.hands.values()))
        elif len(self.finished) < SCORING_PLACES:
            self.scores.append(place_score(self.scores[0], len(self.finished) + 1))
        self.finished.append(player)
        return [Event(EventType.WENT_OUT, player, {"place": len(self.finished)})]

    def _finish(self, last_card: Card) -> list[Event]:
        """End the game when the second-to-last player goes out.

        A final draw card still counts: with two players its cards raise the winner's score.
        """
        penalty = {Value.DRAW_TWO: 2, Value.WILD_DRAW_FOUR: 4}.get(last_card.value, 0)
        penalty += self.pending_draw
        self.pending_draw = 0
        events: list[Event] = []
        if penalty:
            events = self._give_cards(self.players[self._next_seat()], penalty)
        return events + self._go_out(self.current_player) + self._end()

    def _end(self) -> list[Event]:
        """Give the only player who still has cards the next place."""
        self.finished += self.active_players
        self.drawn_card = None
        self.uno_called = False
        self.uno_pending = None
        self._wait_for(Phase.FINISHED)
        return [Event(EventType.FINISHED, self.finished[0])]
