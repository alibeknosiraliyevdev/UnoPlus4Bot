import type {
  Activity, AudienceGroup, Color, Game, HistoryRow, LeaderboardRow, Me, People, Room, Statistics,
} from "../types/api";
import { getInitData } from "./telegram";

/** The server refused the request. `code` says why. */
export class ApiError extends Error {
  readonly code: string;

  constructor(code: string) {
    super(code);
    this.code = code;
  }
}

/** No answer came from the server. */
export class ConnectionError extends Error {}

let token: string | null = null;
export const getToken = () => token;

async function send(method: string, path: string, body?: object): Promise<Response> {
  const headers: Record<string, string> = {};
  if (token) headers.Authorization = `Bearer ${token}`;
  if (body) headers["Content-Type"] = "application/json";
  let response: Response;
  try {
    response = await fetch(`/api/v1${path}`, {
      method,
      headers,
      body: body && JSON.stringify(body),
      signal: AbortSignal.timeout(10_000),
    });
  } catch {
    throw new ConnectionError();
  }
  // The server is down, but the proxy in front of it answers.
  if (response.status >= 502 && response.status <= 504) throw new ConnectionError();
  return response;
}

async function read<T>(response: Response): Promise<T> {
  if (response.status === 204) return undefined as T;
  const body = await response.json().catch(() => null);
  if (!response.ok) throw new ApiError(body?.error?.code ?? "internal_error");
  return body as T;
}

async function request<T>(method: string, path: string, body?: object): Promise<T> {
  let response = await send(method, path, body);
  if (response.status === 401 && token) {
    // The session ran out. Telegram's data may still be fresh enough for a new one.
    await signIn();
    response = await send(method, path, body);
  }
  return read<T>(response);
}

export interface Login {
  user: Me;
  /** Whether the server can connect friends by voice. */
  voice_chat: boolean;
  is_admin: boolean;
}

export async function signIn(): Promise<Login> {
  token = null;
  const response = await send("POST", "/auth/telegram", { init_data: getInitData() });
  const result = await read<Login & { access_token: string }>(response);
  token = result.access_token;
  return result;
}

export type GameAction =
  | { type: "play"; card_id: number; color?: Color }
  | { type: "choose-color"; color: Color }
  | { type: "draw" | "pass" | "uno" | "catch" };

export async function act(gameId: string, { type, ...fields }: GameAction): Promise<Game> {
  const path = `/games/${gameId}/${type}`;
  // The server applies an ID only once, so it is safe to repeat the request after a lost answer.
  const body = { ...fields, action_id: crypto.randomUUID() };
  try {
    return await request<Game>("POST", path, body);
  } catch (error) {
    if (!(error instanceof ConnectionError)) throw error;
    return request<Game>("POST", path, body);
  }
}

export const getRooms = () => request<Room[]>("GET", "/rooms");
export const getRoom = (id: string) => request<Room>("GET", `/rooms/${id}`);
export const openRoom = () => request<Room>("POST", "/rooms");
/** Wait with strangers for a game that starts by itself. */
export const quickPlay = () => request<Room>("POST", "/rooms/quick");
export const leaveRoom = (id: string) => request<void>("POST", `/rooms/${id}/leave`);
/** Send a player away from the room. Only the owner can, while no game is on. */
export const removePlayer = (roomId: string, userId: number) =>
  request<void>("POST", `/rooms/${roomId}/remove`, { user_id: userId });
/** Vote to send away the current player, who has missed a turn. */
export const voteToRemove = (gameId: string, userId: number) =>
  request<void>("POST", `/games/${gameId}/remove`, { user_id: userId });
export const startGame = (roomId: string) => request<Game>("POST", `/rooms/${roomId}/start`);
export const sendMessage = (gameId: string, text: string) =>
  request<void>("POST", `/games/${gameId}/messages`, { text });
/** Write to the others while waiting for the game. */
export const sendRoomMessage = (roomId: string, text: string) =>
  request<void>("POST", `/rooms/${roomId}/messages`, { text });
/** Get into the room's voice chat: where to connect, and with what. */
export const getVoiceAccess = (roomId: string) =>
  request<{ url: string; token: string }>("POST", `/rooms/${roomId}/voice`);
export const complain = (text: string) => request<void>("POST", "/complaints", { text });
export const getStatistics = () => request<Statistics>("GET", "/users/me/stats");
export const getHistory = () => request<HistoryRow[]>("GET", "/users/me/history");
export const getLeaderboard = () => request<LeaderboardRow[]>("GET", "/leaderboard");

/** For the admin: the last days, today included. */
export const getActivity = (days: number) => request<Activity>("GET", `/admin/stats?days=${days}`);
/** For the admin. `before` is the ID of the last person already shown. */
export const getPeople = (group: AudienceGroup, before?: number) =>
  request<People>("GET", `/admin/users?group=${group}${before ? `&before=${before}` : ""}`);
/** Have the bot send the admin a link to someone's profile. */
export const sendProfileLink = (userId: number) =>
  request<void>("POST", `/admin/users/${userId}/link`);

export async function joinRoom(code: string): Promise<Room> {
  const room = await request<{ id: string }>("GET", `/rooms/by-code/${encodeURIComponent(code)}`);
  return request<Room>("POST", `/rooms/${room.id}/join`, { code });
}
