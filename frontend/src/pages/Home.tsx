import { useState } from "react";

import { Button } from "../components/Button";
import { Card } from "../components/Card";
import { useLoaded } from "../hooks/useLoaded";
import { getRoom, getRooms, joinRoom, openRoom, quickPlay } from "../services/api";
import { useApp } from "../store/app";
import type { Room } from "../types/api";

const FAN = [
  { card: { id: -1, value: "U", color: "red" }, place: "-rotate-12 translate-y-3" },
  { card: { id: -2, value: "N", color: "yellow" }, place: "z-1" },
  { card: { id: -3, value: "O", color: "blue" }, place: "rotate-12 translate-y-3" },
] as const;

function roomTitle(room: Room): string {
  const names = room.players.map((player) => player.name).join(", ");
  if (room.mode === "quick") return `Tezkor o'yin: ${names}`;
  return room.mode === "group" ? `Guruh: ${names}` : names;
}

export function Home() {
  const { go, enterRoom, busy, isAdmin } = useApp();
  const rooms = useLoaded(getRooms);
  const [code, setCode] = useState("");

  return (
    <main className="mx-auto flex min-h-dvh max-w-md flex-col gap-6 p-4 pb-[max(1rem,env(safe-area-inset-bottom))]">
      <h1 className="flex justify-center pt-8 pb-4 [--card-width:6.5rem]">
        <span className="sr-only">UNO</span>
        {FAN.map(({ card, place }) => (
          <span key={card.id} aria-hidden="true" className={`-mx-1 ${place}`}>
            <Card card={card} />
          </span>
        ))}
      </h1>

      <Button className="text-lg" disabled={busy} onClick={() => enterRoom(openRoom)}>
        O'yin yaratish
      </Button>
      <Button kind="plain" disabled={busy} onClick={() => enterRoom(quickPlay)}>
        Tezkor o'yin
      </Button>

      <form
        className="flex gap-2"
        onSubmit={(event) => {
          event.preventDefault();
          void enterRoom(() => joinRoom(code.trim()));
        }}
      >
        <input
          value={code}
          onChange={(event) => setCode(event.target.value.toUpperCase())}
          aria-label="Xona kodi"
          placeholder="Xona kodi"
          maxLength={8}
          autoComplete="off"
          autoCapitalize="characters"
          className="min-w-0 grow rounded-xl bg-panel px-4 text-text select-text placeholder:text-muted"
        />
        <Button kind="plain" type="submit" disabled={busy || !code.trim()}>
          Qo'shilish
        </Button>
      </form>

      {rooms.status === "ready" && rooms.data.length > 0 && (
        <section>
          <h2 className="mb-2 font-semibold">Xonalaringiz</h2>
          <ul className="divide-y divide-panel">
            {rooms.data.map((room) => (
              <li key={room.id}>
                <button
                  type="button"
                  disabled={busy}
                  onClick={() => enterRoom(() => getRoom(room.id))}
                  className="flex min-h-12 w-full items-center justify-between gap-3 py-2 text-left"
                >
                  <span className="truncate">{roomTitle(room)}</span>
                  <span className="shrink-0 text-muted">
                    {room.active_game_id ? "O'yin ketmoqda" : `${room.players.length} o'yinchi`}
                  </span>
                </button>
              </li>
            ))}
          </ul>
        </section>
      )}

      <nav className="mt-auto grid grid-cols-2 gap-2">
        <Button kind="plain" onClick={() => go({ name: "profile" })}>
          Profil
        </Button>
        <Button kind="plain" onClick={() => go({ name: "leaderboard" })}>
          Reyting
        </Button>
        <Button kind="plain" onClick={() => go({ name: "rules" })}>
          Qoidalar
        </Button>
        <Button kind="plain" onClick={() => go({ name: "complaint" })}>
          Shikoyatlar
        </Button>
        {isAdmin && (
          <>
            <Button kind="plain" onClick={() => go({ name: "stats" })}>
              Statistika
            </Button>
            {/* A long word, which must fit on narrow screens. */}
            <Button kind="plain" className="px-1!" onClick={() => go({ name: "users" })}>
              Foydalanuvchilar
            </Button>
          </>
        )}
      </nav>
    </main>
  );
}
