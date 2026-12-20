import { Button } from "../../components/Button";
import { Dialog } from "../../components/Dialog";
import type { Game } from "../../types/api";

interface Props {
  game: Game;
  myId: number;
  onClose: () => void;
}

export function ResultsDialog({ game, myId, onClose }: Props) {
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
      <Button className="w-full" onClick={onClose}>
        Xonaga qaytish
      </Button>
    </Dialog>
  );
}
