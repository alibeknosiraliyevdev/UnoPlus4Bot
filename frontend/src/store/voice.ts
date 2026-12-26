import { create } from "zustand";

import { ApiError, ConnectionError, getVoiceAccess } from "../services/api";
import { errorText, microphoneErrorText } from "../services/texts";
import { openCall, type Call } from "../services/voice";
import { useApp } from "./app";

interface VoiceState {
  /** The room whose voice chat the player is in or joining. It goes on from the lobby into the game. */
  roomId: string | null;
  status: "off" | "joining" | "on";
  isMicrophoneOn: boolean;
  /** The others who are connected. */
  people: number[];
  speaking: number[];
  /** Those the player does not want to hear. */
  muted: number[];
  /** The phone plays no sound until the player touches something. */
  isBlocked: boolean;

  /** Start hearing the others, and speak to them. */
  join(roomId: string): Promise<void>;
  leave(): void;
  toggleMicrophone(): Promise<void>;
  toggleMuted(userId: number): void;
  unblock(): Promise<void>;
}

const OFF: Omit<VoiceState, "join" | "leave" | "toggleMicrophone" | "toggleMuted" | "unblock"> = {
  roomId: null,
  status: "off",
  isMicrophoneOn: false,
  people: [],
  speaking: [],
  muted: [],
  isBlocked: false,
};

export const useVoice = create<VoiceState>()((set, get) => {
  let call: Call | null = null;
  /** Grows with each joining and leaving, to notice what comes too late. */
  let attempt = 0;
  /** Rooms where the others were told, so that they hear of it once. */
  const announced = new Set<string>();
  const say = (message: string) => useApp.getState().showMessage(message);

  async function setMicrophone(isOn: boolean): Promise<void> {
    const current = attempt;
    try {
      await call?.setMicrophone(isOn);
      if (current === attempt) set({ isMicrophoneOn: isOn });
    } catch (error) {
      if (current === attempt) say(microphoneErrorText(error));
    }
  }

  return {
    ...OFF,

    async join(roomId) {
      get().leave();
      const current = attempt;
      const isCurrent = () => current === attempt;
      set({ roomId, status: "joining" });
      try {
        const { url, token } = await getVoiceAccess(roomId);
        if (!isCurrent()) return;
        const opened = await openCall(url, token, {
          onPeople: (people) => isCurrent() && set({ people }),
          onSpeaking: (speaking) => isCurrent() && set({ speaking }),
          onBlocked: (isBlocked) => isCurrent() && set({ isBlocked }),
          onLost() {
            if (!isCurrent()) return;
            get().leave();
            say("Ovozli chat uzildi. Qayta qo'shilish uchun mikrofonni bosing.");
          },
        });
        if (!isCurrent()) {
          opened.close();
          return;
        }
        call = opened;
        set({ status: "on" });
      } catch (error) {
        if (!isCurrent()) return;
        get().leave();
        const isOurs = error instanceof ApiError || error instanceof ConnectionError;
        say(isOurs ? errorText(error) : "Ovozli chatga ulanib bo'lmadi. O'yin davom etadi.");
        return;
      }
      if (!announced.has(roomId)) {
        announced.add(roomId);
        void useApp.getState().sendMessage("🎤 Ovozdaman");
      }
      await setMicrophone(true);
    },

    leave() {
      attempt += 1;
      call?.close();
      call = null;
      set(OFF);
    },

    toggleMicrophone: () => setMicrophone(!get().isMicrophoneOn),

    toggleMuted(userId) {
      const isMuted = !get().muted.includes(userId);
      call?.setMuted(userId, isMuted);
      set(({ muted }) => ({
        muted: isMuted ? [...muted, userId] : muted.filter((id) => id !== userId),
      }));
    },

    async unblock() {
      await call?.unblock().catch(() => undefined);
    },
  };
});

// Whoever leaves the room, or is sent away, stops talking too.
useApp.subscribe(({ screen, game, room }) => {
  const { roomId, leave } = useVoice.getState();
  if (!roomId) return;
  if (screen.name !== "lobby" && screen.name !== "game") return leave();
  // Unknown for a moment while a game loads.
  const current = screen.name === "lobby" ? screen.roomId : (game?.room_id ?? room?.id ?? roomId);
  if (current !== roomId) leave();
});
