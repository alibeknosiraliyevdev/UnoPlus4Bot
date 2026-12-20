import { useEffect } from "react";

import { useApp } from "../store/app";
import { Button } from "./Button";

export function Loading() {
  return (
    <p role="status" className="m-auto p-8 text-muted">
      Yuklanmoqda…
    </p>
  );
}

export function Failure({ message, onRetry }: { message: string; onRetry: () => void }) {
  return (
    <div role="alert" className="m-auto flex max-w-xs flex-col gap-4 p-4 text-center">
      <p>{message}</p>
      <Button onClick={onRetry}>Qayta urinish</Button>
    </div>
  );
}

/** Short messages over any screen: a lost connection, or the result of an action. */
export function Notices() {
  const { offline, message, showMessage } = useApp();
  useEffect(() => {
    if (!message) return;
    const timer = setTimeout(() => showMessage(null), 4000);
    return () => clearTimeout(timer);
  }, [message, showMessage]);
  const text = message ?? (offline ? "Aloqa uzildi. Qayta ulanmoqda…" : null);
  return (
    <div role="status" className="pointer-events-none fixed inset-x-0 top-3 z-10 px-4">
      {text && (
        <p className="mx-auto w-fit max-w-sm rounded-xl bg-ink px-4 py-3 text-center text-white ring-1 ring-white/30">
          {text}
        </p>
      )}
    </div>
  );
}
