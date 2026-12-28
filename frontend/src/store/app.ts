import { create } from "zustand";

import * as api from "../services/api";
import { getInitData, getInvitationCode, getRequestedScreen, openChat, vibrate } from "../services/telegram";
import { errorText } from "../services/texts";
import { watch } from "../services/updates";
import type { Game, Me, Person, Room } from "../types/api";

export type Screen =
  | { name: "home" | "profile" | "leaderboard" | "rules" | "complaint" | "users" | "stats" }
  | { name: "lobby"; roomId: string }
  | { name: "game"; gameId: string };

interface AppState {
  status: "loading" | "outside-telegram" | "failed" | "ready";
  failure: string;
  me: Me | null;
  hasVoiceChat: boolean;
  isAdmin: boolean;
  screen: Screen;
  room: Room | null;
  game: Game | null;
  /** When the current decision runs out or a quick game starts, on the clock of `performance.now()`. */
  deadline: number | null;
  offline: boolean;
  /** Something the player asked for is in progress. */
  busy: boolean;
  message: string | null;

  start(): Promise<void>;
  go(screen: Screen): void;
  showMessage(message: string | null): void;
  enterRoom(open: () => Promise<Room>): Promise<void>;
  /** Keep the room up to date until the returned function is called. */
  watchRoom(id: string): () => void;
  startGame(): Promise<void>;
  /** As the owner, send a player away from the room. */
  removePlayer(userId: number): Promise<void>;
  leaveRoom(): Promise<void>;
  watchGame(id: string): () => void;
  /** After a game: follow the others into the next one, and notice when the room closes. */
  watchReplay(roomId: string): () => void;
  act(action: api.GameAction): Promise<boolean>;
  /** Vote to send away the current player, who has missed a turn. The result comes as an update. */
  voteToRemove(userId: number): Promise<void>;
  /** Say something to the other players in the game or the room. Returns what went wrong, if anything. */
  sendMessage(text: string): Promise<string | null>;
  sendComplaint(text: string): Promise<void>;
  /** As the admin, open the chat with someone. */
  openPerson(person: Person): Promise<void>;
}

const lastMessageId = (game: Game) => game.messages.at(-1)?.id ?? 0;

const clockTime = (secondsLeft: number | null) =>
  secondsLeft === null ? null : performance.now() + secondsLeft * 1000;

export const useApp = create<AppState>()((set, get) => {
  /** The player asked to leave, so being refused afterwards is no surprise. */
  let leaving = false;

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

  function watchState<T>(path: string, show: (state: T) => void): () => void {
    return watch<T>(path, {
      onState(state) {
        set({ offline: false });
        show(state);
      },
      onLost: () => set({ offline: true }),
      onRefused(error) {
        get().go({ name: "home" });
        if (!leaving) set({ message: errorText(error) });
      },
    });
  }

  function showRoom(room: Room): void {
    const screen: Screen = room.active_game_id
      ? { name: "game", gameId: room.active_game_id }
      : { name: "lobby", roomId: room.id };
    const deadline = room.active_game_id ? null : clockTime(room.starts_in);
    set({ room, screen, deadline });
  }

  function showGame(game: Game): void {
    const { game: previous, me } = get();
    // An answer and an update can arrive in the wrong order.
    if (previous?.id === game.id) {
      if (previous.version > game.version) return;
      const isOlder = lastMessageId(previous) > lastMessageId(game);
      if (previous.version === game.version && isOlder) return;
    }
    const myTurn = game.current_player_id === me?.id && game.phase !== "finished";
    if (myTurn && previous?.current_player_id !== me?.id) vibrate("turn");
    set({ game, deadline: clockTime(game.seconds_left) });
  }

  return {
    status: "loading",
    failure: "",
    me: null,
    hasVoiceChat: false,
    isAdmin: false,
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
        const { user, voice_chat, is_admin } = await api.signIn();
        set({ me: user, hasVoiceChat: voice_chat, isAdmin: is_admin, status: "ready" });
        const requested = is_admin && getRequestedScreen();
        if (requested) set({ screen: { name: requested } });
      } catch (error) {
        set({ status: "failed", failure: errorText(error) });
        return;
      }
      const code = getInvitationCode();
      if (code) await get().enterRoom(() => api.joinRoom(code));
    },

    go: (screen) => set({ screen, room: null, game: null, deadline: null, offline: false }),
    showMessage: (message) => set({ message }),

    async enterRoom(open) {
      await perform(async () => showRoom(await open()));
    },

    watchRoom: (id) => watchState(`/rooms/${id}`, showRoom),

    async startGame() {
      const { room } = get();
      if (!room) return;
      await perform(async () => {
        const game = await api.startGame(room.id);
        set({ screen: { name: "game", gameId: game.id } });
        showGame(game);
      });
    },

    async removePlayer(userId) {
      const { room } = get();
      if (room) await perform(() => api.removePlayer(room.id, userId));
    },

    async leaveRoom() {
      const { screen, game } = get();
      const roomId = screen.name === "lobby" ? screen.roomId : game?.room_id;
      if (!roomId) return;
      leaving = true;
      await perform(async () => {
        await api.leaveRoom(roomId);
        get().go({ name: "home" });
      });
      leaving = false;
    },

    watchGame: (id) => watchState(`/games/${id}`, showGame),

    watchReplay: (roomId) =>
      watch<Room>(`/rooms/${roomId}`, {
        onState: (room) => (room.active_game_id ? showRoom(room) : set({ room })),
        // The results stay on the screen, and the connection to the game reports problems.
        onLost: () => {},
        onRefused: (error) => {
          const { room } = get();
          set({ room: room && { ...room, status: "closed" } });
          if (error.code === "removed_from_room") set({ message: errorText(error) });
        },
      }),

    act(action) {
      const { screen } = get();
      if (screen.name !== "game") return Promise.resolve(false);
      return perform(async () => showGame(await api.act(screen.gameId, action)));
    },

    async voteToRemove(userId) {
      const { screen } = get();
      if (screen.name === "game") await perform(() => api.voteToRemove(screen.gameId, userId));
    },

    // Not through `perform`: writing must not hold up the game.
    async sendMessage(text) {
      const { screen } = get();
      try {
        if (screen.name === "game") await api.sendMessage(screen.gameId, text);
        else if (screen.name === "lobby") await api.sendRoomMessage(screen.roomId, text);
        return null;
      } catch (error) {
        return errorText(error);
      }
    },

    async sendComplaint(text) {
      await perform(async () => {
        await api.complain(text);
        get().go({ name: "home" });
        set({ message: "Shikoyatingiz qabul qilindi. Rahmat!" });
      });
    },

    async openPerson({ id, username }) {
      if (username) {
        openChat(username);
        return;
      }
      // Telegram lets the app open a chat only by username. A bot's message can link to anyone.
      await perform(async () => {
        await api.sendProfileLink(id);
        set({ message: "Bu odamning username'i yo'q. Profiliga havolani bot sizga yubordi." });
      });
    },
  };
});
