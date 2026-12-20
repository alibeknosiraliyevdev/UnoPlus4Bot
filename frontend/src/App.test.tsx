import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, expect, test, vi } from "vitest";

import App from "./App";
import {
  BLUE_7, failure, fakeServer, GREEN_2, makeGame, makeRoom, openInTelegram, openOutsideTelegram,
  RED_5, type Request, WILD,
} from "./test/server";
import type { Game } from "./types/api";

const button = (name: string | RegExp) => screen.getByRole("button", { name });
const noButton = (name: string | RegExp) =>
  expect(screen.queryByRole("button", { name })).toBeNull();
const actions = (requests: Request[]) =>
  requests.filter((r) => r.method === "POST" && r.path.startsWith("/games/"));

beforeEach(() => openInTelegram());

/** Open the app in the middle of a game. */
async function openGame(game: Partial<Game>, answers: Parameters<typeof fakeServer>[0] = {}) {
  const requests = fakeServer({
    "GET /rooms": { list: [makeRoom({ status: "playing", active_game_id: "game" })] },
    "GET /rooms/room": makeRoom({ status: "playing", active_game_id: "game" }),
    "GET /games/game": makeGame(game),
    ...answers,
  });
  render(<App />);
  fireEvent.click(await screen.findByRole("button", { name: /O'yin ketmoqda/ }));
  await screen.findByRole("list", { name: "Kartalaringiz" });
  return requests;
}

// Opening the app

test("explains where to open the app when it is not in Telegram", async () => {
  openOutsideTelegram();
  render(<App />);

  expect(await screen.findByText(/Telegram ichida ochiladi/)).toBeTruthy();
});

test("signs in with Telegram's data and uses the session", async () => {
  const requests = fakeServer({});
  render(<App />);

  await screen.findByRole("button", { name: "O'yin yaratish" });
  await waitFor(() => expect(requests).toHaveLength(2));
  expect(requests[0].body).toEqual({ init_data: "signed-data" });
  expect(requests[1].authorization).toBe("Bearer token");
});

test("offers to try again when the server cannot be reached", async () => {
  const signedIn = { access_token: "token", user: { id: 1, name: "Ali" } };
  fakeServer({ "POST /auth/telegram": ["offline", signedIn] });
  render(<App />);

  expect(await screen.findByText(/ulanib bo'lmadi/)).toBeTruthy();
  fireEvent.click(button("Qayta urinish"));
  expect(await screen.findByRole("button", { name: "O'yin yaratish" })).toBeTruthy();
});

test("an invitation link leads straight to the room", async () => {
  openInTelegram("ABCD2345");
  const requests = fakeServer({
    "GET /rooms/by-code/ABCD2345": { id: "room" },
    "POST /rooms/room/join": makeRoom(),
    "GET /rooms/room": makeRoom(),
  });
  render(<App />);

  expect(await screen.findByText("ABCD2345")).toBeTruthy();
  expect(requests.find((r) => r.path.endsWith("/join"))?.body).toEqual({ code: "ABCD2345" });
});

test("a wrong code is explained and the player stays on the first screen", async () => {
  fakeServer({ "GET /rooms/by-code/WRONG": failure(404, "room_not_found") });
  render(<App />);

  fireEvent.change(await screen.findByLabelText("Xona kodi"), { target: { value: "wrong" } });
  fireEvent.click(button("Qo'shilish"));

  expect(await screen.findByText(/Xona topilmadi/)).toBeTruthy();
  expect(button("O'yin yaratish")).toBeTruthy();
});

// Lobby

test("the owner starts the game", async () => {
  fakeServer({
    "POST /rooms": makeRoom(),
    "GET /rooms/room": makeRoom(),
    "POST /rooms/room/start": makeGame(),
    "GET /games/game": makeGame(),
  });
  render(<App />);
  fireEvent.click(await screen.findByRole("button", { name: "O'yin yaratish" }));
  expect(await screen.findByText("O'yinchilar: 2/10")).toBeTruthy();

  fireEvent.click(button("O'yinni boshlash"));

  expect(await screen.findByText("Navbat sizda")).toBeTruthy();
});

test("a lonely owner cannot start, and a guest has no start button", async () => {
  const alone = makeRoom({ players: makeRoom().players.slice(0, 1) });
  fakeServer({ "POST /rooms": alone, "GET /rooms/room": makeRoom({ owner_id: 2 }) });
  render(<App />);
  fireEvent.click(await screen.findByRole("button", { name: "O'yin yaratish" }));

  const start = await screen.findByRole("button", { name: "Yana bir o'yinchi kerak" });
  expect((start as HTMLButtonElement).disabled).toBe(true);

  expect(await screen.findByText(/boshlashini kuting/, {}, { timeout: 3000 })).toBeTruthy();
});

// Playing

test("only cards that fit can be pressed", async () => {
  await openGame({});

  expect((button("Qizil 5") as HTMLButtonElement).disabled).toBe(false);
  expect((button("Ko'k 7") as HTMLButtonElement).disabled).toBe(true);
});

test("playing a card sends it with a new action ID", async () => {
  const after = makeGame({ hand: [BLUE_7], current_player_id: 2, playable_card_ids: [], decision: 6 });
  const requests = await openGame({}, { "POST /games/game/play": after });

  fireEvent.click(button("Qizil 5"));

  expect(await screen.findByText("Navbat: Vali")).toBeTruthy();
  const [{ body }] = actions(requests);
  expect(body).toEqual({ card_id: RED_5.id, action_id: expect.stringMatching(/^[0-9a-f-]{36}$/) });
});

test("a wild card asks for a color first", async () => {
  const requests = await openGame({}, { "POST /games/game/play": makeGame({ current_player_id: 2 }) });

  fireEvent.click(button("Rang tanlash"));
  const dialog = screen.getByRole("dialog", { name: "Rangni tanlang" });
  expect(actions(requests)).toHaveLength(0);
  fireEvent.click(within(dialog).getByRole("button", { name: "Yashil" }));

  await waitFor(() => expect(actions(requests)).toHaveLength(1));
  expect(actions(requests)[0].body).toMatchObject({ card_id: WILD.id, color: "green" });
});

test("a wild card as the last card needs no color", async () => {
  const requests = await openGame(
    { hand: [WILD], playable_card_ids: [WILD.id] },
    { "POST /games/game/play": makeGame() },
  );

  fireEvent.click(button("Rang tanlash"));

  await waitFor(() => expect(actions(requests)).toHaveLength(1));
});

test("a color is requested when the game starts with a wild card", async () => {
  const requests = await openGame(
    { phase: "choose_color", color: null, playable_card_ids: [] },
    { "POST /games/game/choose-color": makeGame() },
  );

  fireEvent.click(button("Ko'k"));

  await waitFor(() => expect(actions(requests)[0]?.body).toMatchObject({ color: "blue" }));
});

test("drawing, and keeping the drawn card", async () => {
  const drawn = makeGame({ phase: "after_draw", hand: [GREEN_2, RED_5], playable_card_ids: [10] });
  const requests = await openGame(
    { playable_card_ids: [] },
    { "POST /games/game/draw": drawn, "POST /games/game/pass": makeGame({ current_player_id: 2 }) },
  );
  expect(screen.getByText(/Mos karta yo'q/)).toBeTruthy();

  fireEvent.click(button(/^Karta olish/));
  fireEvent.click(await screen.findByRole("button", { name: "Kartani qoldirish" }));

  await screen.findByText("Navbat: Vali");
  expect(actions(requests).map((r) => r.path)).toEqual(["/games/game/draw", "/games/game/pass"]);
});

test.each([
  ["4 ta karta olish", true],
  ["E'tiroz bildirish", false],
])("answering a Wild Draw Four with %s", async (label, accept) => {
  const requests = await openGame(
    { phase: "challenge", playable_card_ids: [] },
    { "POST /games/game/challenge": makeGame() },
  );

  fireEvent.click(button(label));

  await waitFor(() => expect(actions(requests)[0]?.body).toMatchObject({ accept }));
});

test("calling UNO with two cards, once", async () => {
  const state = { hand: [RED_5, BLUE_7], playable_card_ids: [RED_5.id] };
  const requests = await openGame(state, { "POST /games/game/uno": makeGame(state) });

  fireEvent.click(button("UNO!"));

  await waitFor(() => noButton("UNO!"));
  expect(actions(requests)).toHaveLength(1);
});

test("catching a player who forgot, but not yourself", async () => {
  const requests = await openGame(
    { uno_pending_player_id: 3 },
    { "POST /games/game/catch": makeGame({ uno_pending_player_id: 1 }) },
  );
  noButton("UNO!");

  fireEvent.click(button(/Gani UNO demadi/));

  expect(await screen.findByRole("button", { name: "UNO!" })).toBeTruthy();
  noButton(/Tutish/);
  expect(actions(requests)).toHaveLength(1);
});

test("nothing can be played on another player's turn", async () => {
  await openGame({ current_player_id: 2, playable_card_ids: [] });

  expect((button(/^Karta olish/) as HTMLButtonElement).disabled).toBe(true);
  noButton("UNO!");
});

test("a refused action is explained", async () => {
  await openGame({}, { "POST /games/game/draw": failure(409, "not_your_turn") });

  fireEvent.click(button(/^Karta olish/));

  expect(await screen.findByText("Navbat sizda emas.")).toBeTruthy();
});

test("a lost answer is asked for again with the same action ID", async () => {
  const requests = await openGame(
    {},
    { "POST /games/game/draw": ["offline", makeGame({ current_player_id: 2 })] },
  );

  fireEvent.click(button(/^Karta olish/));

  expect(await screen.findByText("Navbat: Vali")).toBeTruthy();
  const [first, second] = actions(requests);
  expect(second.body).toEqual(first.body);
});

test("a lost connection is shown until it returns", async () => {
  await openGame({}, { "GET /games/game": [makeGame(), "offline", 502, makeGame()] });

  expect(await screen.findByText(/Aloqa uzildi/, {}, { timeout: 3000 })).toBeTruthy();
  await waitFor(() => expect(screen.queryByText(/Aloqa uzildi/)).toBeNull(), { timeout: 4000 });
}, 10_000);

test("an expired session is renewed without the player noticing", async () => {
  const requests = await openGame(
    {},
    { "POST /games/game/draw": [failure(401, "unauthorized"), makeGame({ current_player_id: 2 })] },
  );

  fireEvent.click(button(/^Karta olish/));

  expect(await screen.findByText("Navbat: Vali")).toBeTruthy();
  expect(requests.filter((r) => r.path === "/auth/telegram")).toHaveLength(2);
});

test("leaving asks first", async () => {
  const confirm = vi.spyOn(window, "confirm").mockReturnValueOnce(false).mockReturnValueOnce(true);
  const requests = await openGame({}, { "POST /rooms/room/leave": 204 });
  const left = () => requests.filter((r) => r.path === "/rooms/room/leave").length;

  fireEvent.click(button("Chiqish"));
  await waitFor(() => expect(confirm).toHaveBeenCalledTimes(1));
  expect(left()).toBe(0);

  fireEvent.click(button("Chiqish"));
  expect(await screen.findByRole("button", { name: "O'yin yaratish" })).toBeTruthy();
  expect(left()).toBe(1);
});

test("the results lead back to the room", async () => {
  const results = [
    { user_id: 2, placement: 1, score: 45 },
    { user_id: 1, placement: 2, score: 0 },
    { user_id: 9, placement: 3, score: 0 },
  ];
  await openGame(
    { phase: "finished", results, seconds_left: null },
    { "GET /rooms/room": [makeRoom({ active_game_id: "game" }), makeRoom()] },
  );
  const dialog = screen.getByRole("dialog", { name: "Vali yutdi" });
  expect(within(dialog).getByText("O'yindan chiqqan o'yinchi")).toBeTruthy();

  fireEvent.click(button("Xonaga qaytish"));

  expect(await screen.findByText("O'yinchilar: 2/10")).toBeTruthy();
});

// Results of past games

test("the profile shows totals and past games", async () => {
  fakeServer({
    "GET /users/me/stats": { games_played: 3, wins: 2, losses: 1, win_rate: 2 / 3, total_score: 70 },
    "GET /users/me/history": {
      list: [{ game_id: "g", finished_at: "2026-12-20T10:00:00Z", placement: 2, score: 0, player_count: 4 }],
    },
  });
  render(<App />);
  fireEvent.click(await screen.findByRole("button", { name: "Profil" }));

  expect(await screen.findByText("67%")).toBeTruthy();
  expect(screen.getByText("2-o'rin", { exact: false })).toBeTruthy();
  expect(screen.getByText("20.12.2026")).toBeTruthy();
});

test("an empty leaderboard invites to play, and a failed one can be loaded again", async () => {
  fakeServer({ "GET /leaderboard": ["offline", { list: [] }] });
  render(<App />);
  fireEvent.click(await screen.findByRole("button", { name: "Reyting" }));

  fireEvent.click(await screen.findByRole("button", { name: "Qayta urinish" }));

  expect(await screen.findByText(/Birinchi bo'ling/)).toBeTruthy();
});
