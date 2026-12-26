import type { ReactNode } from "react";

import { Button } from "../../components/Button";
import { Dialog } from "../../components/Dialog";
import type { Game, Room } from "../../types/api";

interface Props {
  game: Game;
  myId: number;
  busy: boolean;
  /** A quick room closes with the game. In the others the players can stay. */
  mode?: Room["mode"];
  /** Nobody is left in the room to play with. */
  isClosed: boolean;
  /** The dialog covers those on the table, and nobody should have to keep talking. */
  voice: ReactNode;
  onPlayAgain: () => void;
  onHome: () => void;
}

export function ResultsDialog({ game, myId, busy, mode, isClosed, voice, onPlayAgain, onHome }: Props) {
  const results = game.results ?? [];
  const winner = results[0];
  return (
    <Dialog title={winner?.user_id === myId ? "Siz yutdingiz!" : `${winner?.name} yutdi`}>
      <ol className="mb-5 divide-y divide-panel">
        {results.map((result) => (
          <li key={result.user_id} className="flex gap-3 py-2">
            <span className="w-6 font-display">{result.placement}</span>
            <span className="flex-1">{result.name}</span>
            {result.score > 0 && <span className="text-muted">+{result.score} ochko</span>}
          </li>
        ))}
      </ol>
      <div className="-mt-2 mb-3 flex justify-center empty:hidden">{voice}</div>
      <div className="flex flex-col gap-2">
        {isClosed && mode !== "quick" && (
          <p className="text-center">
            Boshqa o'yinchi qolmadi, xona yopildi.
            {mode === "group" && " Yangi o'yin uchun guruhda /uno yuboring."}
          </p>
        )}
        {!(isClosed && mode === "group") && (
          <Button disabled={busy} onClick={onPlayAgain}>
            {mode === "quick" ? "Yana o'ynash" : isClosed ? "Yangi xona ochish" : "Qayta o'ynash"}
          </Button>
        )}
        <Button kind="plain" disabled={busy} onClick={onHome}>
          Bosh sahifa
        </Button>
      </div>
    </Dialog>
  );
}
