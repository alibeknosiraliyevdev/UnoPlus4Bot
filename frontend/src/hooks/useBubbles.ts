import { useEffect, useRef, useState } from "react";

import type { Message } from "../types/api";

const VISIBLE_FOR = 5000;

export type Bubbles = Record<number, Message | undefined>;

/** What each player has just written, by player ID. Messages from before are not shown. */
export function useBubbles(messages: Message[] | undefined): Bubbles {
  const lastSeen = useRef<number | null>(null);
  const [bubbles, setBubbles] = useState<Bubbles>({});
  useEffect(() => {
    if (!messages) return;
    const before = lastSeen.current;
    lastSeen.current = Math.max(before ?? 0, messages.at(-1)?.id ?? 0);
    if (before === null) return;
    for (const message of messages.filter(({ id }) => id > before)) {
      setBubbles((old) => ({ ...old, [message.user_id]: message }));
      setTimeout(() => {
        setBubbles((old) =>
          old[message.user_id] === message ? { ...old, [message.user_id]: undefined } : old,
        );
      }, VISIBLE_FOR);
    }
  }, [messages]);
  return bubbles;
}
