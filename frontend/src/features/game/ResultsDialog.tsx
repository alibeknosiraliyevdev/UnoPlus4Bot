import { Button } from "../../components/Button";
import { Dialog } from "../../components/Dialog";
import type { Game } from "../../types/api";

interface Props {
  game: Game;
  myId: number;
  busy: boolean;
  /** A quick room closes after its game, so there is no room to return to. */
  isQuick: boolean;
  onPlayAgain: () => void;
  onHome: () => void;
}

export function ResultsDialog({ game, myId, busy, isQuick, onPlayAgain, onHome }: Props) {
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
        <Button disabled={busy} onClick={onPlayAgain}>
          {isQuick ? "Yana o'ynash" : "Xonaga qaytish"}
        </Button>
        <Button kind="plain" onClick={onHome}>
          Bosh sahifa
        </Button>
      </div>
    </Dialog>
  );
}
