import { useCallback, useEffect, useState } from "react";

import { Avatar } from "../components/Avatar";
import { Button } from "../components/Button";
import { Page } from "../components/Page";
import { Loading } from "../components/Status";
import { Bubble } from "../features/game/Bubble";
import { ChatDialog } from "../features/game/ChatDialog";
import { VoiceControls } from "../features/voice/VoiceControls";
import { useBubbles } from "../hooks/useBubbles";
import { useSecondsLeft } from "../hooks/useSecondsLeft";
import { confirmAction, shareLink } from "../services/telegram";
import { useApp } from "../store/app";
import { useVoice } from "../store/voice";

const MIN_PLAYERS = 2;

export function Lobby() {
  const {
    screen, room, me, busy, deadline, go, watchRoom, startGame, leaveRoom, removePlayer, showMessage,
    sendMessage,
  } = useApp();
  const roomId = screen.name === "lobby" ? screen.roomId : null;
  useEffect(() => (roomId ? watchRoom(roomId) : undefined), [roomId, watchRoom]);
  const seconds = useSecondsLeft(deadline);
  const bubbles = useBubbles(room?.messages);
  const speaking = useVoice((state) => state.speaking);
  const [isChatOpen, setChatOpen] = useState(false);
  /** The newest message when the chat was last open. */
  const [lastRead, setLastRead] = useState(0);
  const isQuick = room?.mode === "quick";
  // In a group the person who opened the room may be away.
  const canStart = room?.mode === "group" || room?.owner_id === me?.id;
  // Nobody can be matched with a player who is not waiting any more.
  const back = useCallback(
    () => (isQuick ? void leaveRoom() : go({ name: "home" })),
    [isQuick, leaveRoom, go],
  );
  if (!room) return <Loading />;

  const ready = room.players.length >= MIN_PLAYERS;
  const unread = room.messages.filter((m) => m.user_id !== me?.id && m.id > lastRead).length;

  function closeChat() {
    setLastRead(room?.messages.at(-1)?.id ?? 0);
    setChatOpen(false);
  }
  const canRemove = !isQuick && room.owner_id === me?.id && room.status === "open";

  async function remove(player: { id: number; name: string }) {
    if (await confirmAction(`${player.name} xonadan chiqarilsinmi? U bu xonaga qaytib kira olmaydi.`)) {
      await removePlayer(player.id);
    }
  }
  const freeSeats = room.max_players - room.players.length;

  async function copyCode(code: string) {
    try {
      await navigator.clipboard.writeText(code);
      showMessage("Kod nusxalandi");
    } catch {
      showMessage(`Nusxalab bo'lmadi. Kod: ${code}`);
    }
  }

  return (
    <Page title={isQuick ? "Tezkor o'yin" : "Xona"} onBack={back}>
      {isQuick ? (
        <p role="status" className="rounded-xl bg-panel p-4 text-center text-lg font-semibold">
          {seconds === null ? "Raqib kutilmoqda…" : `O'yin ${seconds} soniyadan keyin boshlanadi`}
        </p>
      ) : (
        <>
          <section className="flex items-center justify-between gap-3 rounded-xl bg-panel p-4">
            <div>
              <h2 className="text-sm text-muted">Xona kodi</h2>
              <p className="font-display text-2xl tracking-wide select-text">{room.code}</p>
            </div>
            <button type="button" onClick={() => copyCode(room.code)} className="min-h-11 px-2 font-semibold">
              Nusxalash
            </button>
          </section>
          <Button kind="plain" onClick={() => shareLink(room.invitation_link, "Men bilan UNO o'ynang!")}>
            Do'stlarni taklif qilish
          </Button>
        </>
      )}

      <section className="grow">
        <div className="mb-3 flex items-center justify-between gap-3">
          <h2 className="font-semibold">
            O'yinchilar: {room.players.length}/{room.max_players}
          </h2>
          <div className="-mr-2 flex">
            <VoiceControls room={room} players={room.players} myId={me?.id ?? 0} />
            <button
              type="button"
              onClick={() => setChatOpen(true)}
              aria-label={unread ? `Chat, ${unread} ta yangi xabar` : "Chat"}
              className="flex min-h-11 items-center gap-1.5 px-2 font-semibold"
            >
              Chat
              {unread > 0 && (
                <span className="grid h-5 min-w-5 place-items-center rounded-full bg-red px-1 text-xs text-white">
                  {unread}
                </span>
              )}
            </button>
          </div>
        </div>
        <ul className="grid grid-cols-5 gap-x-2 gap-y-4">
          {room.players.map((player) => (
            <li key={player.id} className="relative flex min-w-0 flex-col items-center gap-1 text-center text-sm">
              {bubbles[player.id] && (
                <Bubble key={bubbles[player.id]!.id} message={bubbles[player.id]!} className="top-12" />
              )}
              <Avatar
                user={player}
                className={`size-12 text-lg ${speaking.includes(player.id) ? "speaking" : ""}`}
              />
              <span className="w-full truncate">{player.name}</span>
              {!isQuick && player.id === room.owner_id && <span className="text-muted">Egasi</span>}
              {canRemove && player.id !== me?.id && (
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => remove(player)}
                  aria-label={`${player.name}ni chiqarish`}
                  className="-mt-2 min-h-9 px-1 text-xs font-semibold text-muted underline"
                >
                  Chiqarish
                </button>
              )}
            </li>
          ))}
          {Array.from({ length: freeSeats }, (_, index) => (
            <li key={`free-${index}`} aria-hidden="true" className="flex justify-center">
              <span className="size-12 rounded-full border-2 border-dashed border-muted/50" />
            </li>
          ))}
        </ul>
      </section>

      <div className="flex flex-col gap-2">
        {!isQuick && canStart && (
          <Button disabled={busy || !ready} onClick={startGame}>
            {ready ? "O'yinni boshlash" : "Yana bir o'yinchi kerak"}
          </Button>
        )}
        {!isQuick && !canStart && (
          <p className="py-3 text-center text-muted">Xona egasi o'yinni boshlashini kuting.</p>
        )}
        <button type="button" disabled={busy} onClick={leaveRoom} className="min-h-12 font-semibold text-muted">
          Xonadan chiqish
        </button>
      </div>
      {isChatOpen && (
        <ChatDialog
          messages={room.messages}
          myId={me?.id ?? 0}
          notice={null}
          backLabel="Xonaga qaytish"
          onSend={sendMessage}
          onClose={closeChat}
        />
      )}
    </Page>
  );
}
