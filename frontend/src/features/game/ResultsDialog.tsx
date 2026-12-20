import { Button } from "../../components/Button";
import { Dialog } from "../../components/Dialog";
import type { Game, Room } from "../../types/api";

interface Props {
  game: Game;
  myId: number;
  busy: boolean;
  /** Friends stay in their private room. Other rooms close with the game. */
  mode?: Room["mode"];
  /** Nobody is left in the private room to play with. */
  isClosed: boolean;
  onPlayAgain: () => void;
  onHome: () => void;
}

export function ResultsDialog({ game, myId, busy, mode, isClosed, onPlayAgain, onHome }: Props) {
  const results = game.results ?? [];
  const winner = results[0];
  // Players who left are no longer in the list of players.
  const name = (id?: number) =>
    game.players.find((player) => player.id === id)?.name ?? "O'yindan chiqqan o'yinchi";
  return (
    <Dialog title={winner?.user_id === myId ? "Siz yutdingiz!" : `${name(winner?.user_id)} yutdi`}>
      <p className="mb-3">G'olib {winner?.score} ochko oldi.</p>
      <ol className="mb-5 divide-y divide-panel">
        {results.map((result) => (
          <li key={result.user_id} className="flex gap-3 py-2">
            <span className="w-6 font-display">{result.placement}</span>
            {name(result.user_id)}
          </li>
        ))}
      </ol>
      <div className="flex flex-col gap-2">
        {isClosed && mode !== "quick" && mode !== "group" && (
          <p className="text-center">Boshqa o'yinchi qolmadi, xona yopildi.</p>
        )}
        {mode === "group" ? (
          <p className="text-center">Yangi o'yin uchun guruhda /uno yuboring.</p>
        ) : (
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
