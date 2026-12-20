import { useEffect, useRef } from "react";

import { Card } from "../../components/Card";
import type { Game } from "../../types/api";

interface Props {
  game: Game;
  disabled: boolean;
  onPlay: (cardId: number) => void;
}

const COLOR_ORDER = ["red", "yellow", "green", "blue", null];

/** My cards, grouped by color. Cards that can be played stand higher than the rest. */
export function Hand({ game, disabled, onPlay }: Props) {
  const list = useRef<HTMLUListElement>(null);
  const playable = new Set(game.playable_card_ids);
  const cards = [...game.hand].sort(
    (a, b) =>
      COLOR_ORDER.indexOf(a.color) - COLOR_ORDER.indexOf(b.color) || a.value.localeCompare(b.value),
  );
  // With many cards, the ones that can be played may be outside the screen.
  useEffect(() => {
    const first = list.current?.querySelector("[data-playable]");
    first?.scrollIntoView?.({ inline: "center", block: "nearest" });
  }, [game.decision]);

  return (
    <ul
      ref={list}
      aria-label="Kartalaringiz"
      className="flex shrink-0 overflow-x-auto px-4 pt-6 pb-2 [--card-width:5.25rem] before:m-auto after:m-auto"
    >
      {cards.map((card) => {
        const canPlay = playable.has(card.id);
        return (
          // The next card covers part of this one. Its corner stays visible.
          <li key={card.id} className="card-new w-[2.6rem] shrink-0 last:w-(--card-width)">
            <button
              type="button"
              data-playable={canPlay || undefined}
              disabled={disabled || !canPlay}
              onClick={() => onPlay(card.id)}
              className={`block rounded-lg transition-transform duration-200 ${canPlay ? "-translate-y-4" : "brightness-75"}`}
            >
              <Card card={card} />
            </button>
          </li>
        );
      })}
    </ul>
  );
}
