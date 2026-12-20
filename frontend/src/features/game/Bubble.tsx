import type { Message } from "../../types/api";
import { EMOJI } from "./emoji";

/** What a player has just said. The parent decides where it appears. */
export function Bubble({ message, className }: { message: Message; className: string }) {
  const isEmoji = message.text in EMOJI;
  return (
    <span
      className={`bubble pointer-events-none absolute z-10 w-max max-w-28 rounded-xl bg-white px-2.5 text-ink shadow-[0_2px_6px_rgb(0_0_0/0.35)] ${isEmoji ? "text-3xl" : "py-1.5 text-left text-sm leading-tight"} ${className}`}
    >
      <span className="line-clamp-3 break-words">{message.text}</span>
    </span>
  );
}
