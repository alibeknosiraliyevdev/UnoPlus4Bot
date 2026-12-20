import type { SVGProps } from "react";

import { cardName } from "../services/texts";
import { COLORS, type Card as CardData, type Color } from "../types/api";

export const COLOR_VALUES: Record<Color, string> = {
  red: "var(--color-red)",
  blue: "var(--color-blue)",
  green: "var(--color-green)",
  yellow: "var(--color-yellow)",
};

/** Every color has its own shape, so cards can be told apart without seeing colors. */
export function Shape({ color, ...svg }: { color: Color } & Omit<SVGProps<SVGSVGElement>, "color">) {
  return (
    <svg viewBox="0 0 100 100" aria-hidden="true" fill="currentColor" {...svg}>
      {color === "red" && <circle cx="50" cy="50" r="46" />}
      {color === "blue" && <rect x="9" y="9" width="82" height="82" rx="8" />}
      {color === "green" && <path d="M50 6 L96 90 H4 Z" />}
      {color === "yellow" && <path d="M50 2 L98 50 L50 98 L2 50 Z" />}
    </svg>
  );
}

const ICONS: Record<string, string> = {
  skip: "M22 78 L78 22 M50 10 a40 40 0 1 0 .01 0",
  reverse: "M12 36 H80 M60 14 L82 36 L60 58 M88 70 H20 M40 48 L18 70 L40 92",
};
const LABELS: Record<string, string> = { draw_two: "+2", wild: "", wild_draw_four: "+4" };

function Symbol({ value }: { value: string }) {
  if (!ICONS[value]) return LABELS[value] ?? value;
  return (
    <svg viewBox="0 0 100 100" className="size-[0.9em]" fill="none" stroke="currentColor" strokeWidth="14">
      <path d={ICONS[value]} />
    </svg>
  );
}

const FRAME =
  "relative grid aspect-[5/7] w-(--card-width) shrink-0 place-items-center overflow-hidden rounded-[12%/8.6%] border-[length:calc(var(--card-width)*0.05)] border-white font-display shadow-[0_1px_3px_rgb(0_0_0/0.45)]";

/** The face of a card. Set its size with the `--card-width` variable. */
export function Card({ card }: { card: CardData }) {
  return (
    <div
      role="img"
      aria-label={cardName(card)}
      className={`${FRAME} ${card.color === "yellow" ? "text-ink" : "text-white"}`}
      style={{ background: card.color ? COLOR_VALUES[card.color] : "var(--color-ink)" }}
    >
      {card.color ? (
        <Shape color={card.color} className="absolute w-[84%] text-black/15" />
      ) : (
        <div className="absolute inset-x-[16%] grid grid-cols-2 gap-[8%]">
          {COLORS.map((color) => (
            <Shape key={color} color={color} style={{ color: COLOR_VALUES[color] }} />
          ))}
        </div>
      )}
      <span
        className="relative leading-none"
        style={{
          fontSize: "calc(var(--card-width) * 0.5)",
          textShadow: card.color ? undefined : "0 0 0.12em var(--color-ink), 0 0 0.25em var(--color-ink)",
        }}
      >
        <Symbol value={card.value} />
      </span>
      {/* Stays visible when the next card in the hand covers this one. */}
      <span
        aria-hidden="true"
        className="absolute top-[5%] left-[8%] leading-none"
        style={{ fontSize: "calc(var(--card-width) * 0.21)" }}
      >
        {card.value === "wild" ? "★" : <Symbol value={card.value} />}
      </span>
    </div>
  );
}

export function CardBack() {
  return (
    <div className={`${FRAME} bg-ink`} aria-hidden="true">
      <div className="absolute inset-[16%] rotate-12 rounded-[14%] border-[length:calc(var(--card-width)*0.05)] border-white/25" />
      <div className="absolute inset-[30%] rotate-12 rounded-[14%] bg-white/25" />
    </div>
  );
}
