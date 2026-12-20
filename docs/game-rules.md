# Game rules

How `backend/app/game_engine` plays classic UNO, including choices the classic rules leave open.
A game is one round for 2 to 10 players.

## Turn

- Play a card that matches the color in play or the value of the top card, or play a wild card.
- Or draw one card. If it fits, the player may play that card or pass. Otherwise the turn ends.
- Drawing is allowed even with a playable card in hand, so no card, not even Wild Draw Four, has to be played.
- When the draw pile is empty, the discard pile except its top card is reshuffled.

## Special cards

| Card           | Effect                                                                        |
| -------------- | ----------------------------------------------------------------------------- |
| Skip           | The next player loses their turn                                              |
| Reverse        | The direction changes; with two players it acts like Skip                     |
| Draw Two       | The next player plays a Draw Two too, or draws all the cards and loses the turn |
| Wild           | The player chooses the color                                                  |
| Wild Draw Four | The player chooses the color; the next player draws four and loses their turn |

**Draw Twos add up.** A player hit by Draw Two may answer with a Draw Two of any color, and then the next
player faces four cards, and so on. A player without one, or who prefers not to play it, draws them all
and loses the turn. Nothing else can be played on them, and Wild Draw Four cannot be stacked. If the
player they are aimed at leaves, they are cancelled.

**Challenge.** Wild Draw Four is allowed only without a card of the color in play, but the game lets
a player bluff. The next player can accept it or challenge:

- If it was a bluff, the bluffer draws four and the challenger takes a normal turn.
- If not, the challenger draws six and loses the turn.

**First card.** It acts as if the dealer had played it. After Reverse the dealer starts, after Wild
the first player chooses the color and then plays, and Wild Draw Four is shuffled back.

## UNO

A player calls UNO just before playing their second-to-last card or right after it. Until the next
turn starts, anyone can catch a player who forgot, who then draws one card.

## Time limit

Each decision has 30 seconds. After that the game decides:

| Waiting for                | Result                                                |
| -------------------------- | ----------------------------------------------------- |
| A card                     | The player draws one card, or the cards of the Draw Twos, and loses the turn |
| Playing the drawn card     | The player keeps it and loses the turn                |
| A color                    | The color the player holds most                       |
| A Wild Draw Four response  | Accepted: the player draws four and loses the turn    |

Missing three turns in a row counts as leaving. The server decides this, not the engine.

The engine has no clock. The caller measures `TURN_SECONDS` and calls `timeout()` only if
`decision` is still the number it was when the timer started.

## Leaving

A player who leaves is out of the game and their cards go back into the draw pile. The others play on,
and the last one remaining wins. Leaving counts as a loss: the first to leave takes the last place. An
unanswered Wild Draw Four is cancelled if the player who played it or the player it hits leaves.

## End and score

The first player without cards wins. If the last card is Draw Two or Wild Draw Four, the next player
still draws. The winner scores the points left in all other hands: number cards count their number,
Skip, Reverse and Draw Two count 20, wild cards count 50. The others are ranked by fewest points and
share a place when equal.
