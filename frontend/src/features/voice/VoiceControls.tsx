import { useState } from "react";

import { useApp } from "../../store/app";
import { useVoice } from "../../store/voice";
import type { PublicUser, Room } from "../../types/api";
import { VoiceDialog } from "./VoiceDialog";

function Microphone({ isOff }: { isOff?: boolean }) {
  return (
    <svg
      viewBox="0 0 24 24"
      aria-hidden="true"
      className="size-5"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
    >
      <rect x="9" y="3" width="6" height="11" rx="3" fill={isOff ? "none" : "currentColor"} />
      <path d="M5 11a7 7 0 0 0 14 0 M12 18v3" />
      {isOff && <path d="M4 3 L20 21" />}
    </svg>
  );
}

interface Props {
  room: Pick<Room, "id" | "mode">;
  players: PublicUser[];
  myId: number;
  /** On the colored table of a game. */
  onTable?: boolean;
}

/** Joins the voice chat of a room. Once in it, turns the microphone on and off. */
export function VoiceControls({ room, players, myId, onTable }: Props) {
  const hasVoiceChat = useApp((state) => state.hasVoiceChat);
  const { status, isMicrophoneOn, people, isBlocked, join, toggleMicrophone, unblock } = useVoice();
  const [isOpen, setOpen] = useState(false);
  // Strangers in a quick room do not talk.
  if (!hasVoiceChat || room.mode === "quick") return null;

  if (status !== "on") {
    return (
      <button
        type="button"
        disabled={status === "joining"}
        onClick={() => join(room.id)}
        aria-label={status === "joining" ? "Ovozli chatga ulanmoqda" : "Ovozli chatga qo'shilish"}
        className="flex min-h-11 items-center gap-1 px-2 font-semibold disabled:animate-pulse"
      >
        <Microphone />
        Ovoz
      </button>
    );
  }
  const lit = onTable ? "bg-white text-ink" : "bg-text text-page";
  return (
    <>
      <button
        type="button"
        onClick={toggleMicrophone}
        aria-pressed={isMicrophoneOn}
        aria-label="Mikrofon"
        className="grid size-11 place-items-center"
      >
        <span className={`grid size-9 place-items-center rounded-full ${isMicrophoneOn ? lit : ""}`}>
          <Microphone isOff={!isMicrophoneOn} />
        </span>
      </button>
      {isBlocked ? (
        <button type="button" onClick={unblock} className="min-h-11 px-2 font-semibold underline">
          Eshitish
        </button>
      ) : (
        <button
          type="button"
          onClick={() => setOpen(true)}
          aria-label={`Ovozli chatda ${people.length + 1} kishi`}
          className="flex min-h-11 min-w-9 items-center justify-center gap-0.5 font-semibold"
        >
          {people.length + 1}
          <svg viewBox="0 0 24 24" aria-hidden="true" className="size-4" fill="currentColor">
            <circle cx="12" cy="8" r="4.5" />
            <path d="M3 21a9 7.5 0 0 1 18 0z" />
          </svg>
        </button>
      )}
      {isOpen && <VoiceDialog players={players} myId={myId} onClose={() => setOpen(false)} />}
    </>
  );
}
