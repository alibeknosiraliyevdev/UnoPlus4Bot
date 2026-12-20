import pytest

from app.game_engine import EventType, GameRuleError, Phase, UnoGame
from engine.helpers import A, B, C, Color, ErrorCode, card_id, counts, make_game, play


def refuses(game: UnoGame, code: ErrorCode, action: str, *args: object) -> None:
    """The action fails with this code and leaves the game unchanged."""
    before = game.to_dict()
    with pytest.raises(GameRuleError) as caught:
        getattr(game, action)(*args)
    assert caught.value.code is code
    assert game.to_dict() == before


# Matching


@pytest.mark.parametrize("name", ["r9", "b5", "rs", "w", "w4"])
def test_matching_cards_can_be_played(name: str) -> None:
    game = make_game(f"{name} g1 g2", "y1 y2", top="r5")

    play(game, A, name)

    assert game.top_card.id not in [card.id for card in game.hands[A]]
    assert counts(game)[0] == 2


@pytest.mark.parametrize("name", ["b9", "bs", "gd"])
def test_other_cards_cannot(name: str) -> None:
    game = make_game(f"{name} g1", "y1 y2", top="r5")

    refuses(game, ErrorCode.CARD_NOT_PLAYABLE, "play", A, card_id(game, A, name))


@pytest.mark.parametrize("action", ["s", "r", "d"])
def test_action_cards_match_by_symbol(action: str) -> None:
    game = make_game(f"b{action} g1 g2", "y1 y2", "y3 y4", top=f"r{action}")

    play(game, A, f"b{action}")

    assert game.color is Color.BLUE


def test_chosen_color_must_be_followed() -> None:
    game = make_game("w g1 g2", "r1 b1 y1", top="r5")
    play(game, A, "w", Color.BLUE)

    refuses(game, ErrorCode.CARD_NOT_PLAYABLE, "play", B, card_id(game, B, "r1"))
    play(game, B, "b1")


# Who may act


def test_only_the_current_player_acts() -> None:
    game = make_game("r1 r2", "r3 r4", "r6 r7")

    refuses(game, ErrorCode.NOT_YOUR_TURN, "play", B, card_id(game, B, "r3"))
    refuses(game, ErrorCode.NOT_YOUR_TURN, "draw", B)
    refuses(game, ErrorCode.UNKNOWN_PLAYER, "draw", 99)


def test_cards_of_others_cannot_be_played() -> None:
    game = make_game("r1 r2", "r3 r4")

    refuses(game, ErrorCode.CARD_NOT_IN_HAND, "play", A, card_id(game, B, "r3"))


def test_actions_need_their_phase() -> None:
    game = make_game("r1 w r2", "r3 r4")

    for action in ("pass_turn", "accept_draw_four", "challenge_draw_four"):
        refuses(game, ErrorCode.WRONG_PHASE, action, A)
    refuses(game, ErrorCode.WRONG_PHASE, "choose_color", A, Color.RED)
    play(game, A, "w")
    refuses(game, ErrorCode.WRONG_PHASE, "play", A, card_id(game, A, "r1"))
    refuses(game, ErrorCode.WRONG_PHASE, "draw", A)


# Special cards


def test_number_card_passes_the_turn() -> None:
    game = make_game("r1 r2", "r3 r4", "r6 r7")

    assert play(game, A, "r1") == [EventType.PLAYED]
    assert game.current_player == B


def test_skip() -> None:
    game = make_game("rs r2 r1", "r3 r4", "r6 r7")

    assert play(game, A, "rs") == [EventType.PLAYED, EventType.SKIPPED]
    assert game.current_player == C


def test_reverse_changes_direction() -> None:
    game = make_game("rr r2 r1", "r3 r4 r9", "r6 r7 r8")

    assert play(game, A, "rr") == [EventType.PLAYED, EventType.REVERSED]
    assert game.current_player == C
    play(game, C, "r6")
    assert game.current_player == B


@pytest.mark.parametrize("name", ["rs", "rr"])
def test_two_player_reverse_acts_like_skip(name: str) -> None:
    game = make_game(f"{name} r2 r1", "r3 r4")

    assert play(game, A, name) == [EventType.PLAYED, EventType.SKIPPED]
    assert game.current_player == A


def test_draw_two_can_be_answered_with_another() -> None:
    game = make_game("rd r2 r1", "bd r4 b5", "gd r7")

    play(game, A, "rd")
    assert (game.current_player, game.pending_draw) == (B, 2)
    # Only another Draw Two, of any color, can be played.
    assert game.view_for(B).playable_card_ids == [card_id(game, B, "bd")]
    refuses(game, ErrorCode.CARD_NOT_PLAYABLE, "play", B, card_id(game, B, "r4"))
    play(game, B, "bd")
    assert (game.current_player, game.pending_draw) == (C, 4)
    play(game, C, "gd")

    # The first player has none and draws all six.
    assert game.view_for(A).playable_card_ids == []
    events = game.draw(A)
    assert [(e.type, e.data) for e in events] == [
        (EventType.DREW, {"count": 6}),
        (EventType.SKIPPED, {}),
    ]
    assert counts(game) == [8, 2, 1]
    assert (game.current_player, game.pending_draw, game.color) == (B, 0, Color.GREEN)
    assert game.view_for(B).playable_card_ids == []


def test_drawing_is_allowed_with_a_draw_two_in_hand() -> None:
    game = make_game("rd r2 r1", "bd r4", "r6 r7")
    play(game, A, "rd")

    game.draw(B)

    assert counts(game) == [2, 4, 2]
    assert (game.current_player, game.phase, game.pending_draw) == (C, Phase.PLAY, 0)


def test_running_out_of_time_draws_the_cards_of_draw_twos() -> None:
    game = make_game("rd r2 r1", "bd r4", "r6 r7")
    play(game, A, "rd")

    game.timeout()

    assert counts(game) == [2, 4, 2]
    assert game.current_player == C


def test_draw_twos_are_cancelled_when_their_target_leaves() -> None:
    game = make_game("rd r2 r1", "bd r4", "r6 r7")
    play(game, A, "rd")

    game.remove_player(B)

    assert (game.current_player, game.pending_draw) == (C, 0)
    play(game, C, "r6")


def test_a_winning_draw_two_passes_on_what_was_pending() -> None:
    game = make_game("rd r2", "bd", "r6 r7")
    play(game, A, "rd")

    play(game, B, "bd")

    assert game.winner == B
    assert counts(game) == [1, 0, 6]


def test_pending_draw_twos_are_saved() -> None:
    game = make_game("rd r2 r1", "bd r4", "r6 r7")
    play(game, A, "rd")

    saved = game.to_dict()
    assert UnoGame.from_dict(saved).pending_draw == 2
    del saved["pending_draw"]
    assert UnoGame.from_dict(saved).pending_draw == 0


def test_wild_waits_for_a_color() -> None:
    game = make_game("w r2 r1", "r3 r4", "r6 r7")

    play(game, A, "w")
    assert (game.current_player, game.phase, game.color) == (A, Phase.CHOOSE_COLOR, None)
    refuses(game, ErrorCode.NOT_YOUR_TURN, "choose_color", B, Color.BLUE)

    game.choose_color(A, Color.GREEN)
    assert (game.current_player, game.phase, game.color) == (B, Phase.PLAY, Color.GREEN)


def test_color_is_only_for_wild_cards() -> None:
    game = make_game("r1 r2", "r3 r4")

    refuses(game, ErrorCode.COLOR_NOT_ALLOWED, "play", A, card_id(game, A, "r1"), Color.BLUE)


# Wild Draw Four


def test_accepted_draw_four() -> None:
    game = make_game("w4 b1 b2", "r3 r4", "r6 r7")
    play(game, A, "w4", Color.BLUE)
    assert (game.current_player, game.phase) == (B, Phase.CHALLENGE)
    refuses(game, ErrorCode.WRONG_PHASE, "draw", B)
    refuses(game, ErrorCode.NOT_YOUR_TURN, "challenge_draw_four", C)

    game.accept_draw_four(B)

    assert counts(game) == [2, 6, 2]
    assert (game.current_player, game.phase, game.color) == (C, Phase.PLAY, Color.BLUE)


def test_successful_challenge_makes_the_bluffer_draw() -> None:
    game = make_game("w4 r1 b2", "b3 r4", "r6 r7")
    play(game, A, "w4", Color.BLUE)

    events = game.challenge_draw_four(B)

    assert events[0].data == {"successful": True}
    assert counts(game) == [6, 2, 2]
    assert (game.current_player, game.phase, game.color) == (B, Phase.PLAY, Color.BLUE)


def test_successful_challenge_finds_the_bluffer_when_playing_backwards() -> None:
    game = make_game("rr r1 r2", "r6 r7", "w4 r3 b1")
    play(game, A, "rr")
    play(game, C, "w4", Color.BLUE)

    game.challenge_draw_four(B)

    assert counts(game) == [2, 2, 6]


@pytest.mark.parametrize("rest", ["b5 b2", "w b2"])
def test_failed_challenge_costs_six_cards(rest: str) -> None:
    """Holding the same number or another wild card is not a bluff: only the color counts."""
    game = make_game(f"w4 {rest}", "b3 r4", "r6 r7", top="r5")
    play(game, A, "w4", Color.BLUE)

    events = game.challenge_draw_four(B)

    assert events[0].data == {"successful": False}
    assert counts(game) == [2, 8, 2]
    assert game.current_player == C


def test_bluff_is_judged_by_the_color_chosen_before() -> None:
    game = make_game("w b1 b2", "w4 b3 g1", "r6 r7")
    play(game, A, "w", Color.BLUE)
    play(game, B, "w4", Color.RED)

    assert game.challenge_draw_four(C)[0].data == {"successful": True}


# Drawing


def test_drawn_card_that_fits_can_be_played() -> None:
    game = make_game("r1 b2", "r3 r4", draws="r9")
    game.draw(A)
    assert (game.current_player, game.phase) == (A, Phase.AFTER_DRAW)

    refuses(game, ErrorCode.ONLY_DRAWN_CARD, "play", A, card_id(game, A, "r1"))
    refuses(game, ErrorCode.WRONG_PHASE, "draw", A)
    play(game, A, "r9")

    assert (game.current_player, game.drawn_card) == (B, None)


def test_drawn_card_can_be_kept() -> None:
    game = make_game("b1 b2", "r3 r4", draws="r9")
    game.draw(A)

    game.pass_turn(A)

    assert (counts(game), game.current_player, game.phase) == ([3, 2], B, Phase.PLAY)


def test_drawn_card_that_does_not_fit_ends_the_turn() -> None:
    game = make_game("b1 b2", "r3 r4", draws="b9")

    game.draw(A)

    assert (counts(game), game.current_player) == ([3, 2], B)


def test_discard_pile_is_reshuffled_when_the_draw_pile_runs_out() -> None:
    game = make_game("b1 b2", "rd r4 r3", top="r5")
    game.discard_pile = [*game.draw_pile, *game.discard_pile]
    game.draw_pile = [game.discard_pile.pop(0)]
    available = len(game.discard_pile) - 1
    game.seat = 1

    play(game, B, "rd")
    game.draw(A)

    assert counts(game) == [4, 2]
    # Player 1 got the last old card and one reshuffled card; the old top card was reshuffled too.
    assert len(game.draw_pile) == available
    assert len(game.discard_pile) == 1


def test_draws_fewer_cards_when_all_are_in_hands() -> None:
    game = make_game("b1 b2", "r3 r4")
    game.hands[B] += game.draw_pile
    game.draw_pile = []

    events = game.draw(A)

    assert events[0].data == {"count": 0}
    assert (counts(game)[0], game.current_player) == (2, B)


# UNO


@pytest.mark.parametrize("before", [True, False])
def test_calling_uno_prevents_a_penalty(before: bool) -> None:
    game = make_game("r1 r2", "r3 r4")
    if before:
        game.call_uno(A)
    play(game, A, "r1")
    if not before:
        assert game.uno_pending == A
        game.call_uno(A)

    refuses(game, ErrorCode.NOBODY_TO_CATCH, "catch_uno", B)


def test_forgotten_uno_costs_one_card() -> None:
    game = make_game("r1 r2", "r3 r4", "r6 r7")
    play(game, A, "r1")
    refuses(game, ErrorCode.NOBODY_TO_CATCH, "catch_uno", A)

    events = game.catch_uno(C)

    assert (events[0].player, events[0].data) == (A, {"by": C})
    assert counts(game) == [2, 2, 2]
    assert game.current_player == B
    refuses(game, ErrorCode.NOBODY_TO_CATCH, "catch_uno", B)


def test_uno_can_be_caught_while_choosing_a_color() -> None:
    game = make_game("w r2", "r3 r4")
    play(game, A, "w")

    game.catch_uno(B)

    assert counts(game) == [2, 2]
    assert game.phase is Phase.CHOOSE_COLOR


@pytest.mark.parametrize("action", ["draw", "timeout", "play"])
def test_uno_cannot_be_caught_after_the_next_turn_starts(action: str) -> None:
    game = make_game("r1 r2", "r3 r4 r6", "r7 r8")
    play(game, A, "r1")

    match action:
        case "draw":
            game.draw(B)
        case "timeout":
            game.timeout()
        case _:
            play(game, B, "r3")

    refuses(game, ErrorCode.NOBODY_TO_CATCH, "catch_uno", C)


def test_uno_needs_two_cards_on_your_turn() -> None:
    game = make_game("r1 r2 r9", "r3 r4")

    refuses(game, ErrorCode.CANNOT_CALL_UNO, "call_uno", A)
    refuses(game, ErrorCode.CANNOT_CALL_UNO, "call_uno", B)


def test_uno_call_is_lost_when_drawing_instead() -> None:
    game = make_game("r1 r2", "r3 r4", draws="r9")
    game.call_uno(A)
    refuses(game, ErrorCode.CANNOT_CALL_UNO, "call_uno", A)

    game.draw(A)

    assert not game.uno_called


# The end


def test_first_empty_hand_wins() -> None:
    game = make_game("r1", "r3 w", "r6")
    assert game.winner is None
    with pytest.raises(ValueError, match="not finished"):
        game.results()

    assert play(game, A, "r1") == [EventType.PLAYED, EventType.FINISHED]

    assert game.winner == A
    assert [(r.player, r.placement, r.score) for r in game.results()] == [
        (A, 1, 59),
        (C, 2, 0),
        (B, 3, 0),
    ]
    refuses(game, ErrorCode.GAME_FINISHED, "draw", B)
    refuses(game, ErrorCode.GAME_FINISHED, "timeout")


@pytest.mark.parametrize(("last", "drawn"), [("rd", 2), ("w4", 4), ("w", 0), ("rs", 0)])
def test_final_draw_card_still_counts(last: str, drawn: int) -> None:
    game = make_game(last, "b3 b4", "r6")

    play(game, A, last)

    assert game.winner == A
    assert counts(game) == [0, 2 + drawn, 1]


# Timeouts


@pytest.mark.parametrize("drawn", ["r9", "b9"])
def test_timeout_draws_one_card_and_passes(drawn: str) -> None:
    game = make_game("r1 b2", "r3 r4", draws=drawn)

    assert game.timeout()[0].type is EventType.TIMED_OUT

    assert (counts(game), game.current_player, game.phase) == ([3, 2], B, Phase.PLAY)


def test_timeout_after_drawing_does_not_draw_again() -> None:
    game = make_game("b1 b2", "r3 r4", draws="r9")
    game.draw(A)

    game.timeout()

    assert (counts(game), game.current_player) == ([3, 2], B)


def test_timeout_chooses_the_most_common_color() -> None:
    game = make_game("w g1 g2 b1", "r3 r4")
    play(game, A, "w")

    game.timeout()

    assert (game.color, game.current_player) == (Color.GREEN, B)


def test_timeout_accepts_a_draw_four() -> None:
    game = make_game("w4 r1 b2", "r3 r4", "r6 r7")
    play(game, A, "w4", Color.BLUE)

    game.timeout()

    assert (counts(game), game.current_player) == ([2, 6, 2], C)


def test_decision_number_tells_timers_apart() -> None:
    game = make_game("r1 r2", "r3 r4")
    start = game.decision
    play(game, A, "r1")
    after_play = game.decision
    game.call_uno(A)

    assert after_play > start
    assert game.decision == after_play  # calling UNO gives the next player no extra time


# Leaving


def test_leaving_on_your_turn_passes_it_on() -> None:
    game = make_game("r1 r2", "r3 r4", "r6 r7")
    cards = len(game.draw_pile)

    events = game.remove_player(A)

    assert [event.type for event in events] == [EventType.LEFT]
    assert (game.players, game.current_player, game.phase) == ([B, C], B, Phase.PLAY)
    assert len(game.draw_pile) == cards + 2
    refuses(game, ErrorCode.UNKNOWN_PLAYER, "remove_player", A)


def test_leaving_on_your_turn_follows_the_direction() -> None:
    game = make_game("rr r1 r2", "r3 r4", "r6 r7", "r8 r9")
    play(game, A, "rr")

    game.remove_player(4)

    assert game.current_player == C


@pytest.mark.parametrize("leaver", [A, C])
def test_leaving_on_another_turn_changes_nothing_else(leaver: int) -> None:
    game = make_game("r1 r2", "r3 r4", "r6 r7")
    play(game, A, "r1")
    decision = game.decision

    game.remove_player(leaver)

    assert (game.current_player, game.decision) == (B, decision)
    refuses(game, ErrorCode.NOBODY_TO_CATCH, "catch_uno", B) if leaver == A else game.catch_uno(B)


def test_last_player_wins_when_the_others_leave() -> None:
    game = make_game("r1 r2", "r3 r4", "r6 r7")
    game.remove_player(C)

    events = game.remove_player(A)

    assert events[-1].type is EventType.FINISHED
    assert [(r.player, r.placement, r.score) for r in game.results()] == [
        (B, 1, 0),
        (A, 2, 0),
        (C, 3, 0),
    ]
    refuses(game, ErrorCode.GAME_FINISHED, "remove_player", B)


@pytest.mark.parametrize(("leaver", "current"), [(A, B), (B, C)])
def test_leaving_cancels_an_open_draw_four(leaver: int, current: int) -> None:
    game = make_game("w4 r1 b2", "r3 r4", "r6 r7")
    play(game, A, "w4", Color.BLUE)

    game.remove_player(leaver)

    assert (game.current_player, game.phase, game.color) == (current, Phase.PLAY, Color.BLUE)
    assert sorted(counts(game)) == [2, 2]


def test_bystander_leaving_keeps_an_open_draw_four() -> None:
    game = make_game("w4 r1 b2", "r3 r4", "r6 r7")
    play(game, A, "w4", Color.BLUE)

    game.remove_player(C)

    assert game.phase is Phase.CHALLENGE
    assert game.challenge_draw_four(B)[0].data == {"successful": True}
    assert counts(game) == [6, 2]


@pytest.mark.parametrize("wild", ["w", "w4"])
def test_leaving_while_choosing_a_color_picks_one(wild: str) -> None:
    game = make_game(f"{wild} g1 g2", "r3 r4", "r6 r7")
    play(game, A, wild)

    game.remove_player(A)

    assert (game.current_player, game.phase, game.color) == (B, Phase.PLAY, Color.GREEN)
