import { useEffect } from "react";

/** Repeat an update while the component is shown and the app is visible. */
export function usePolling(update: () => Promise<void>, milliseconds: number): void {
  useEffect(() => {
    let timer: ReturnType<typeof setTimeout>;
    let stopped = false;
    async function run() {
      if (!document.hidden) await update();
      if (!stopped) timer = setTimeout(run, milliseconds);
    }
    void run();
    return () => {
      stopped = true;
      clearTimeout(timer);
    };
  }, [update, milliseconds]);
}
