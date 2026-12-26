import { Avatar } from "../../components/Avatar";
import type { Bubbles } from "../../hooks/useBubbles";
import { useVoice } from "../../store/voice";
import type { Game, GamePlayer } from "../../types/api";
import { Bubble } from "./Bubble";

/** The other players in seating order, starting after me. */
export function opponentsOf(game: Game, myId: number): GamePlayer[] {
  const me = game.players.findIndex((player) => player.id === myId);
  return [...game.players.slice(me + 1), ...game.players.slice(0, me)];
}

interface Props {
  game: Game;
  myId: number;
  bubbles: Bubbles;
}

export function Opponents({ game, myId, bubbles }: Props) {
  const opponents = opponentsOf(game, myId);
  const speaking = useVoice((state) => state.speaking);
  // Nine opponents must fit in two rows on a small phone.
  const crowded = opponents.length > 4;
  return (
    <ul
      aria-label="Raqiblar"
      className="mx-auto flex max-w-sm shrink-0 flex-wrap justify-center gap-x-1 gap-y-2 px-2 pt-1.5"
    >
      {opponents.map((player) => {
        const isCurrent = player.id === game.current_player_id;
        const bubble = bubbles[player.id];
        return (
          <li
            key={player.id}
            aria-current={isCurrent || undefined}
            className={`relative flex flex-col items-center text-center ${crowded ? "w-[3.9rem] text-xs" : "w-[4.25rem] text-sm"}`}
          >
            <span className="relative">
              <Avatar user={player} className={`${crowded ? "size-9" : "size-12 text-lg"} ${isCurrent ? "ring-4 ring-white" : ""} ${speaking.includes(player.id) ? "speaking" : ""}`} />
              <span
                role="img"
                aria-label={
                  player.place === null ? `${player.card_count} ta karta` : `${player.place}-o'rin`
                }
                className={`absolute -bottom-1 grid place-items-center rounded-sm bg-white px-1 text-ink ${
                  player.place === null
                    ? "-right-2 h-7 min-w-5 font-display text-sm"
                    : "left-1/2 h-5 -translate-x-1/2 text-xs font-semibold whitespace-nowrap"
                }`}
              >
                {/* Out of cards: the place they took. */}
                {player.place === null ? player.card_count : `${player.place}-o'rin`}
              </span>
            </span>
            <span className="mt-1 w-full truncate">{player.name}</span>
            {bubble && <Bubble key={bubble.id} message={bubble} className={crowded ? "top-11" : "top-14"} />}
          </li>
        );
      })}
    </ul>
  );
}
