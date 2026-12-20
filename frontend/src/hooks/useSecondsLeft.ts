import { useEffect, useState } from "react";

const secondsUntil = (deadline: number | null) =>
  deadline === null ? null : Math.max(0, Math.ceil((deadline - performance.now()) / 1000));

/** Whole seconds until a moment on the clock of `performance.now()`. */
export function useSecondsLeft(deadline: number | null): number | null {
  const [seconds, setSeconds] = useState(() => secondsUntil(deadline));
  useEffect(() => {
    setSeconds(secondsUntil(deadline));
    if (deadline === null) return;
    const timer = setInterval(() => setSeconds(secondsUntil(deadline)), 250);
    return () => clearInterval(timer);
  }, [deadline]);
  return seconds;
}
