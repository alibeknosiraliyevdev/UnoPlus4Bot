import { act } from "@testing-library/react";
import { vi } from "vitest";

import { useApp } from "../store/app";
import type { Card, Game, Room } from "../types/api";

const initialState = useApp.getState();

export interface Request {
  method: string;
  path: string;
  body: Record<string, unknown> | undefined;
  authorization: string | undefined;
}

type Answer = object | number | "offline";

export const USER = { id: 1, name: "Ali", photo_url: null, username: "ali" };
export const failure = (status: number, code: string) => ({ status, error: { code } });

const sockets = new Map<string, FakeSocket>();

class FakeSocket {
  onopen: (() => void) | null = null;
  onmessage: ((event: { data: string }) => void) | null = null;
  onclose: ((event: { code: number; reason: string }) => void) | null = null;
  readonly path: string;
  readonly answer: (path: string, body: Request["body"]) => Answer;

  constructor(url: string, answer: FakeSocket["answer"]) {
    this.path = new URL(url).pathname.replace("/ws/v1", "");
    this.answer = answer;
    sockets.set(this.path, this);
    setTimeout(() => this.onopen?.());
  }

  send(data: string) {
    const answer = this.answer(this.path, JSON.parse(data));
    if (answer === "offline") this.onclose?.({ code: 1006, reason: "" });
    else if (typeof answer === "object" && "error" in answer && "status" in answer) {
      const { code } = answer.error as { code: string };
      this.onclose?.({ code: 4000 + (answer.status as number), reason: code });
    } else this.onmessage?.({ data: JSON.stringify(answer) });
  }

  close() {
    if (sockets.get(this.path) === this) sockets.delete(this.path);
  }
}

export const isWatching = (path: string) => sockets.has(path);

/** Send a new state to the app, as the server does after a change. */
export const push = (path: string, state: Room | Game) =>
  act(() => sockets.get(path)!.onmessage!({ data: JSON.stringify(state) }));

/** End the app's connection. */
export const cut = (path: string, code = 1006, reason = "") =>
  act(() => sockets.get(path)!.onclose!({ code, reason }));

/**
 * Replace the API. Answers are looked up by "METHOD /path", or "WATCH /path" for the first state a
 * WebSocket sends. A list is used up one by one.
 */
export function fakeServer(answers: Record<string, Answer | Answer[]>): Request[] {
  const requests: Request[] = [];
  const all: Record<string, Answer | Answer[]> = {
    "POST /auth/telegram": { access_token: "token", user: USER },
    "GET /rooms": { list: [] },
    ...answers,
  };
  function next(key: string): Answer {
    const found = all[key];
    const answer = Array.isArray(found) ? (found.length > 1 ? found.shift() : found[0]) : found;
    if (answer === undefined) throw new Error(`unexpected request: ${key}`);
    return answer;
  }
  sockets.clear();
  vi.stubGlobal(
    "WebSocket",
    class extends FakeSocket {
      constructor(url: string) {
        super(url, (path, body) => {
          requests.push({ method: "WATCH", path, body, authorization: undefined });
          return next(`WATCH ${path}`);
        });
      }
    },
  );
  vi.stubGlobal("fetch", async (url: string, init: RequestInit) => {
    const path = url.replace("/api/v1", "");
    const headers = init.headers as Record<string, string>;
    requests.push({
      method: init.method!,
      path,
      body: init.body ? JSON.parse(String(init.body)) : undefined,
      authorization: headers.Authorization,
    });
    const answer = next(`${init.method} ${path}`);
    if (answer === "offline") throw new TypeError("network");
    if (typeof answer === "number") return new Response(null, { status: answer });
    if ("error" in answer && "status" in answer) {
      return Response.json({ error: answer.error }, { status: answer.status as number });
    }
    return Response.json("list" in answer ? answer.list : answer);
  });
  return requests;
}

/** Open the app as if Telegram had started it. */
export function openInTelegram(startParam?: string): void {
  useApp.setState(initialState, true);
  window.Telegram = {
    WebApp: {
      initData: "signed-data",
      initDataUnsafe: { start_param: startParam },
      isVersionAtLeast: () => false,
    },
  } as unknown as typeof window.Telegram;
}

export function openOutsideTelegram(): void {
  useApp.setState(initialState, true);
  window.Telegram = undefined;
}

export function makeRoom(changes: Partial<Room> = {}): Room {
  return {
    id: "room",
    mode: "private",
    status: "open",
    owner_id: 1,
    max_players: 10,
    code: "ABCD2345",
    invitation_link: "https://t.me/TestBot?startapp=ABCD2345",
    players: [
      { id: 1, name: "Ali", photo_url: null, seat: 0 },
      { id: 2, name: "Vali", photo_url: null, seat: 1 },
    ],
    active_game_id: null,
    starts_in: null,
    messages: [],
    ...changes,
  };
}

export const RED_5: Card = { id: 10, value: "5", color: "red" };
export const BLUE_7: Card = { id: 11, value: "7", color: "blue" };
export const GREEN_2: Card = { id: 12, value: "2", color: "green" };
export const WILD: Card = { id: 100, value: "wild", color: null };

export function makeGame(changes: Partial<Game> = {}): Game {
  return {
    id: "game",
    version: 1,
    room_id: "room",
    phase: "play",
    players: [
      { id: 1, name: "Ali", photo_url: null, card_count: 4, place: null },
      { id: 2, name: "Vali", photo_url: null, card_count: 6, place: null },
      { id: 3, name: "Gani", photo_url: null, card_count: 2, place: null },
    ],
    hand: [RED_5, BLUE_7, GREEN_2, WILD],
    playable_card_ids: [RED_5.id, WILD.id],
    top_card: { id: 20, value: "skip", color: "red" },
    color: "red",
    draw_pile_count: 50,
    current_player_id: 1,
    direction: 1,
    decision: 5,
    seconds_left: 30,
    uno_pending_player_id: null,
    pending_draw: 0,
    last_uno_call: null,
    removal_vote: null,
    results: null,
    messages: [],
    ...changes,
  };
}
