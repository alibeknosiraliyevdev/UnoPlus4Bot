import { Avatar } from "../../components/Avatar";
import { Button } from "../../components/Button";
import { Dialog } from "../../components/Dialog";
import { useVoice } from "../../store/voice";
import type { PublicUser } from "../../types/api";

interface Props {
  players: PublicUser[];
  myId: number;
  onClose: () => void;
}

/** Who is in the voice chat, whom not to hear, and the way out. */
export function VoiceDialog({ players, myId, onClose }: Props) {
  const { people, speaking, muted, toggleMuted, leave } = useVoice();
  const others = players.filter((player) => player.id !== myId && people.includes(player.id));
  return (
    <Dialog title="Ovozli chat" onClose={onClose}>
      {others.length === 0 ? (
        <p className="mb-5">
          Hozircha faqat siz bor. Do'stlaringiz ham "Ovoz" tugmasini bossa, gaplasha olasiz.
        </p>
      ) : (
        <ul className="mb-5 max-h-[50dvh] divide-y divide-panel overflow-y-auto">
          {others.map((player) => {
            const isMuted = muted.includes(player.id);
            return (
              <li key={player.id} className="flex items-center gap-3 py-2">
                <Avatar user={player} />
                <span className="min-w-0 grow">
                  <span className="block truncate">{player.name}</span>
                  {(isMuted || speaking.includes(player.id)) && (
                    <span className="block text-sm text-muted">
                      {isMuted ? "eshitilmaydi" : "gapiryapti"}
                    </span>
                  )}
                </span>
                <button
                  type="button"
                  onClick={() => toggleMuted(player.id)}
                  aria-label={`${player.name}ni ${isMuted ? "eshitish" : "eshitmaslik"}`}
                  className="min-h-11 shrink-0 px-2 font-semibold underline"
                >
                  {isMuted ? "Eshitish" : "Eshitmaslik"}
                </button>
              </li>
            );
          })}
        </ul>
      )}
      <div className="flex flex-col gap-2">
        <Button onClick={leave}>Ovozli chatdan chiqish</Button>
        <Button kind="plain" onClick={onClose}>
          Yopish
        </Button>
      </div>
    </Dialog>
  );
}
