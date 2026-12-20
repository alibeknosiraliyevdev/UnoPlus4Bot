import { create } from "zustand";

import * as api from "../services/api";
import { getInitData, getInvitationCode, vibrate } from "../services/telegram";
import { errorText } from "../services/texts";
import type { Game, Me, Room } from "../types/api";

export type Screen =
  | { name: "home" | "profile" | "leaderboard" }
  | { name: "lobby"; roomId: string }
  | { name: "game"; gameId: string };

interface AppState {
  status: "loading" | "outside-telegram" | "failed" | "ready";
  failure: string;
  me: Me | null;
  screen: Screen;
  room: Room | null;
  game: Game | null;
  /** When the current decision runs out, on the clock of `performance.now()`. */
  deadline: number | null;
  offline: boolean;
  /** Something the player asked for is in progress. */
  busy: boolean;
  message: string | null;

  start(): Promise<void>;
  go(screen: Screen): void;
  showMessage(message: string | null): void;
  enterRoom(open: () => Promise<Room>): Promise<void>;
  refreshRoom(): Promise<void>;
  startGame(): Promise<void>;
  leaveRoom(): Promise<void>;
  refreshGame(): Promise<void>;
  act(action: api.GameAction): Promise<boolean>;
}

export const useApp = create<AppState>()((set, get) => {
  /** Run something the player asked for: one thing at a time, with errors shown. */
  async function perform(task: () => Promise<void>): Promise<boolean> {
    if (get().busy) return false;
    set({ busy: true });
    try {
      await task();
      set({ offline: false });
      return true;
    } catch (error) {
      vibrate("error");
      set({ message: errorText(error) });
      return false;
    } finally {
      set({ busy: false });
    }
  }

  /** Run a background update. A lost connection is shown until an update succeeds. */
  async function update(task: () => Promise<void>): Promise<void> {
    try {
      await task();
      set({ offline: false });
    } catch (error) {
      if (error instanceof api.ConnectionError) {
        set({ offline: true });
      } else {
        get().go({ name: "home" });
        set({ message: errorText(error) });
      }
    }
  }

  function showRoom(room: Room): void {
    const screen: Screen = room.active_game_id
      ? { name: "game", gameId: room.active_game_id }
      : { name: "lobby", roomId: room.id };
    set({ room, screen });
  }

  function showGame(game: Game): void {
    const { game: previous, me } = get();
    const myTurn = game.current_player_id === me?.id && game.phase !== "finished";
    if (myTurn && previous?.current_player_id !== me?.id) vibrate("turn");
    const deadline =
      game.seconds_left === null ? null : performance.now() + game.seconds_left * 1000;
    set({ game, deadline });
  }

  return {
    status: "loading",
    failure: "",
    me: null,
    screen: { name: "home" },
    room: null,
    game: null,
    deadline: null,
    offline: false,
    busy: false,
    message: null,

    async start() {
      if (!getInitData()) {
        set({ status: "outside-telegram" });
        return;
      }
      set({ status: "loading" });
      try {
        set({ me: await api.signIn(), status: "ready" });
      } catch (error) {
        set({ status: "failed", failure: errorText(error) });
        return;
      }
      const code = getInvitationCode();
      if (code) await get().enterRoom(() => api.joinRoom(code));
    },

    go: (screen) => set({ screen, room: null, game: null, deadline: null }),
    showMessage: (message) => set({ message }),

    async enterRoom(open) {
      await perform(async () => showRoom(await open()));
    },

    async refreshRoom() {
      const { screen, busy, room: shown } = get();
      // With nothing shown yet, no action can be changing it.
      if (screen.name !== "lobby" || (busy && shown)) return;
      await update(async () => {
        const room = await api.getRoom(screen.roomId);
        // The player may have gone elsewhere or started something in the meantime.
        if (get().screen === screen && !get().busy) {
          if (room.active_game_id) showRoom(room);
          else set({ room });
        }
      });
    },

    async startGame() {
      const { room } = get();
      if (!room) return;
      await perform(async () => {
        const game = await api.startGame(room.id);
        set({ screen: { name: "game", gameId: game.id } });
        showGame(game);
      });
    },

    async leaveRoom() {
      const { screen, game } = get();
      const roomId = screen.name === "lobby" ? screen.roomId : game?.room_id;
      if (!roomId) return;
      await perform(async () => {
        await api.leaveRoom(roomId);
        get().go({ name: "home" });
      });
    },

    async refreshGame() {
      const { screen, busy, game } = get();
      if (screen.name !== "game" || (busy && game) || game?.results) return;
      await update(async () => {
        const next = await api.getGame(screen.gameId);
        // Skip this answer if an action ran since the question: it may be older than the action.
        if (get().screen === screen && get().game === game && !get().busy) showGame(next);
      });
    },

    act(action) {
      const { screen } = get();
      if (screen.name !== "game") return Promise.resolve(false);
      return perform(async () => showGame(await api.act(screen.gameId, action)));
    },
  };
});
