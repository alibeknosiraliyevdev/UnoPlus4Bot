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

/** Replace the API. Answers are looked up by "METHOD /path"; a list is used up one by one. */
export function fakeServer(answers: Record<string, Answer | Answer[]>): Request[] {
  const requests: Request[] = [];
  const all: Record<string, Answer | Answer[]> = {
    "POST /auth/telegram": { access_token: "token", user: USER },
    "GET /rooms": { list: [] },
    ...answers,
  };
  vi.stubGlobal("fetch", async (url: string, init: RequestInit) => {
    const path = url.replace("/api/v1", "");
    const headers = init.headers as Record<string, string>;
    requests.push({
      method: init.method!,
      path,
      body: init.body ? JSON.parse(String(init.body)) : undefined,
      authorization: headers.Authorization,
    });
    const found = all[`${init.method} ${path}`];
    const answer = Array.isArray(found) ? (found.length > 1 ? found.shift() : found[0]) : found;
    if (answer === undefined) throw new Error(`unexpected request: ${init.method} ${path}`);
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
    room_id: "room",
    phase: "play",
    players: [
      { id: 1, name: "Ali", photo_url: null, card_count: 4 },
      { id: 2, name: "Vali", photo_url: null, card_count: 6 },
      { id: 3, name: "Gani", photo_url: null, card_count: 2 },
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
    results: null,
    ...changes,
  };
}
