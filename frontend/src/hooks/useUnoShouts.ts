import { useEffect, useRef } from "react";

import { prepareSounds, shoutUno } from "../services/sound";
import type { UnoCall } from "../types/api";

/**
 * Let other players' UNO calls be heard. Your own call plays when you press the button, and calls
 * made before the table was opened stay quiet.
 */
export function useUnoShouts(call: UnoCall | null | undefined, myId: number | undefined) {
  const heard = useRef<number | null | undefined>(undefined);

  useEffect(prepareSounds, []);

  useEffect(() => {
    if (call === undefined) return;
    const sequence = call?.sequence ?? null;
    const isNew = heard.current !== undefined && sequence !== null && sequence !== heard.current;
    heard.current = sequence;
    if (isNew && call?.user_id !== myId) shoutUno();
  }, [call, myId]);
}
