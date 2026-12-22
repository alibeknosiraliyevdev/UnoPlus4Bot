# Game rules

How `backend/app/game_engine` plays classic UNO, including choices the classic rules leave open.
A game is one round for 2 to 10 players.

Players read the same rules in Uzbek in the bot (`/rules`) and on the Rules screen of the Mini App;
change those too when a rule changes.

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
| Draw Two       | The next player adds a draw card, or draws all the cards and loses the turn   |
| Wild           | The player chooses the color                                                  |
| Wild Draw Four | The player chooses the color; the next player adds one or draws all the cards |

**Draw cards add up.** A player hit by Draw Two may answer with a Draw Two of any color or a Wild Draw
Four, and one hit by Wild Draw Four with another Wild Draw Four. The next player then faces all the cards,
and so on. A player who cannot or does not want to answer draws them all and loses the turn. Nothing else
can be played on them. If the player they are aimed at leaves, they are cancelled.

Wild Draw Four can be played at any time, so there is no challenge.

**First card.** It acts as if the dealer had played it. After Reverse the dealer starts, after Wild
the first player chooses the color and then plays, and Wild Draw Four is shuffled back.

## UNO

A player calls UNO just before playing their second-to-last card or right after it. Until the next
turn starts, anyone can catch a player who forgot, who then draws one card.

Every player hears the call: the game state carries the latest one, and the Mini App plays a
recorded shout when it changes.

## Time limit

Each decision has 30 seconds. After that the game decides:

| Waiting for            | Result                                                                    |
| ---------------------- | ------------------------------------------------------------------------- |
| A card                 | The player draws one card, or the cards of draw cards, and loses the turn |
| Playing the drawn card | The player keeps it and loses the turn                                    |
| A color                | The color the player holds most                                           |

Missing three turns in a row counts as leaving. The others need not wait that long: once a player has
missed a turn and their turn comes again, the others can vote to send them away, and when more than half
of them agree, the player is out as if they had left. Doing anything on the table cancels the votes. The
server decides all this, not the engine.

The engine has no clock. The caller measures `TURN_SECONDS` and calls `timeout()` only if
`decision` is still the number it was when the timer started.

## Leaving

A player who leaves is out of the game and their cards go back into the draw pile. The others play on.
Leaving counts as a loss: the first to leave takes the last place. If everyone else leaves before anyone
has run out of cards, the last one remaining wins. A player who has already run out of cards can leave
and keeps their place.

## End and score

The first player without cards wins, but the game goes on: the next one takes second place, and so on,
until only one player still has cards. That player is last. With two players the game ends at once.

Players without cards are skipped and watch the rest of the game. Their last card still counts: they
choose the color of a wild card, and the next player has to answer a draw card. If the card ends the
game, the next player simply draws.

The first three players to run out of cards score: each gets the points in the hands of those still
playing at that moment. Number cards count their number, Skip, Reverse and Draw Two count 20, wild
cards count 50. Later places and the last player get nothing, and only first place counts as a win.
Second place may score more than the winner when the others drew many cards in between.

A game that everyone has abandoned is stopped without results, unless somebody has already won it. Then
the missing players are taken out one by one, and the winner keeps the win.
