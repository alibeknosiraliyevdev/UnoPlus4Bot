import { useEffect, type ReactNode } from "react";

import { showBackButton } from "../services/telegram";

interface Props {
  title: string;
  onBack: () => void;
  children: ReactNode;
}

/** A screen with a title and Telegram's back button. */
export function Page({ title, onBack, children }: Props) {
  useEffect(() => showBackButton(onBack), [onBack]);
  return (
    <main className="mx-auto flex min-h-dvh max-w-md flex-col gap-5 p-4 pb-[max(1rem,env(safe-area-inset-bottom))]">
      <header className="flex items-center justify-between gap-3">
        <h1 className="font-display text-[min(1.5rem,6.4vw)]">{title}</h1>
        <button type="button" onClick={onBack} className="-mr-2 min-h-11 px-2 text-muted">
          Orqaga
        </button>
      </header>
      {children}
    </main>
  );
}
