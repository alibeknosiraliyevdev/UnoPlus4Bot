import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, expect, test, vi } from "vitest";

import App from "./App";
import {
  BLUE_7, cut, failure, fakeServer, GREEN_2, isWatching, makeGame, makeRoom, openInTelegram,
  openOutsideTelegram, push, RED_5, type Request, WILD,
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
    "WATCH /games/game": makeGame(game),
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
    "WATCH /rooms/room": makeRoom(),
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
    "WATCH /rooms/room": makeRoom(),
    "POST /rooms/room/start": makeGame(),
    "WATCH /games/game": makeGame(),
  });
  render(<App />);
  fireEvent.click(await screen.findByRole("button", { name: "O'yin yaratish" }));
  expect(await screen.findByText("O'yinchilar: 2/10")).toBeTruthy();

  fireEvent.click(button("O'yinni boshlash"));

  expect(await screen.findByText("Navbat sizda")).toBeTruthy();
});

test("a lonely owner cannot start, and a guest has no start button", async () => {
  const alone = makeRoom({ players: makeRoom().players.slice(0, 1) });
  fakeServer({ "POST /rooms": alone, "WATCH /rooms/room": alone });
  render(<App />);
  fireEvent.click(await screen.findByRole("button", { name: "O'yin yaratish" }));

  const start = await screen.findByRole("button", { name: "Yana bir o'yinchi kerak" });
  expect((start as HTMLButtonElement).disabled).toBe(true);

  push("/rooms/room", makeRoom({ owner_id: 2 }));
  expect(screen.getByText(/boshlashini kuting/)).toBeTruthy();
});

test("the owner can remove a player, after asking", async () => {
  const confirm = vi.spyOn(window, "confirm").mockReturnValueOnce(false).mockReturnValueOnce(true);
  const requests = fakeServer({
    "POST /rooms": makeRoom(),
    "WATCH /rooms/room": makeRoom(),
    "POST /rooms/room/remove": 204,
  });
  render(<App />);
  fireEvent.click(await screen.findByRole("button", { name: "O'yin yaratish" }));
  const removing = () => requests.filter((r) => r.path === "/rooms/room/remove");

  fireEvent.click(await screen.findByRole("button", { name: "Valini chiqarish" }));
  await waitFor(() => expect(confirm).toHaveBeenCalledTimes(1));
  expect(removing()).toHaveLength(0);
  fireEvent.click(button("Valini chiqarish"));

  await waitFor(() => expect(removing()[0]?.body).toEqual({ user_id: 2 }));
  noButton("Alini chiqarish");
  push("/rooms/room", makeRoom({ owner_id: 2 }));
  noButton("Valini chiqarish");
});

test("a removed player is sent home and told why", async () => {
  fakeServer({ "POST /rooms": makeRoom({ owner_id: 2 }), "WATCH /rooms/room": makeRoom({ owner_id: 2 }) });
  render(<App />);
  fireEvent.click(await screen.findByRole("button", { name: "O'yin yaratish" }));
  await waitFor(() => expect(isWatching("/rooms/room")).toBe(true));

  cut("/rooms/room", 4403, "removed_from_room");

  expect(await screen.findByText("Xona egasi sizni bu xonadan chiqardi.")).toBeTruthy();
  expect(button("O'yin yaratish")).toBeTruthy();
});

test("players write to each other while waiting for the game", async () => {
  const requests = fakeServer({
    "POST /rooms": makeRoom(),
    "WATCH /rooms/room": makeRoom(),
    "POST /rooms/room/messages": 204,
  });
  render(<App />);
  fireEvent.click(await screen.findByRole("button", { name: "O'yin yaratish" }));
  await waitFor(() => expect(isWatching("/rooms/room")).toBe(true));

  push("/rooms/room", makeRoom({ messages: [{ id: 1, user_id: 2, name: "Vali", text: "Salom" }] }));
  const players = screen.getAllByRole("listitem");
  expect(players.some((item) => within(item).queryByText("Salom"))).toBe(true);

  fireEvent.click(button("Chat, 1 ta yangi xabar"));
  const dialog = screen.getByRole("dialog", { name: "Chat" });
  fireEvent.change(within(dialog).getByLabelText("Xabar"), { target: { value: "Boshlaymizmi?" } });
  fireEvent.click(button("Yuborish"));
  await waitFor(() =>
    expect(requests.find((r) => r.path === "/rooms/room/messages")?.body).toEqual({
      text: "Boshlaymizmi?",
    }),
  );

  fireEvent.click(button("Xonaga qaytish"));
  expect(button("Chat")).toBeTruthy();
});

test("the lobby shows who comes, and follows the owner into the game", async () => {
  fakeServer({
    "POST /rooms": makeRoom(),
    "WATCH /rooms/room": makeRoom(),
    "WATCH /games/game": makeGame(),
  });
  render(<App />);
  fireEvent.click(await screen.findByRole("button", { name: "O'yin yaratish" }));
  await waitFor(() => expect(isWatching("/rooms/room")).toBe(true));

  const gani = { id: 3, name: "Gani", photo_url: null, seat: 2 };
  push("/rooms/room", makeRoom({ players: [...makeRoom().players, gani] }));
  expect(screen.getByText("O'yinchilar: 3/10")).toBeTruthy();

  push("/rooms/room", makeRoom({ status: "playing", active_game_id: "game" }));
  expect(await screen.findByText("Navbat sizda")).toBeTruthy();
  expect(isWatching("/rooms/room")).toBe(false);
});

test("anyone in a group room can start the game", async () => {
  const room = makeRoom({ mode: "group", owner_id: 2 });
  fakeServer({
    "GET /rooms": { list: [room] },
    "GET /rooms/room": room,
    "WATCH /rooms/room": room,
    "POST /rooms/room/start": makeGame(),
    "WATCH /games/game": makeGame(),
  });
  render(<App />);
  fireEvent.click(await screen.findByRole("button", { name: /Guruh: Ali, Vali/ }));

  fireEvent.click(await screen.findByRole("button", { name: "O'yinni boshlash" }));

  expect(await screen.findByText("Navbat sizda")).toBeTruthy();
});

test("an outsider learns that the room belongs to a group", async () => {
  openInTelegram("ABCD2345");
  fakeServer({
    "GET /rooms/by-code/ABCD2345": { id: "room" },
    "POST /rooms/room/join": failure(403, "not_group_member"),
  });
  render(<App />);

  expect(await screen.findByText(/faqat guruh a'zolari uchun/)).toBeTruthy();
});

// Quick play

const quickRoom = (changes = {}) => makeRoom({ mode: "quick", ...changes });

test("quick play waits, counts down and starts by itself", async () => {
  const alone = quickRoom({ players: makeRoom().players.slice(0, 1) });
  fakeServer({
    "POST /rooms/quick": alone,
    "WATCH /rooms/room": alone,
    "WATCH /games/game": makeGame(),
  });
  render(<App />);
  fireEvent.click(await screen.findByRole("button", { name: "Tezkor o'yin" }));

  expect(await screen.findByText("Raqib kutilmoqda…")).toBeTruthy();
  noButton(/boshlash|o'yinchi kerak|taklif/);
  await waitFor(() => expect(isWatching("/rooms/room")).toBe(true));
  push("/rooms/room", quickRoom({ starts_in: 15 }));
  expect(await screen.findByText("O'yin 15 soniyadan keyin boshlanadi")).toBeTruthy();

  push("/rooms/room", quickRoom({ status: "playing", active_game_id: "game" }));
  expect(await screen.findByText("Navbat sizda")).toBeTruthy();
});

test("going back from quick play gives up the seat", async () => {
  const requests = fakeServer({
    "POST /rooms/quick": quickRoom(),
    "WATCH /rooms/room": quickRoom(),
    "POST /rooms/room/leave": 204,
  });
  render(<App />);
  fireEvent.click(await screen.findByRole("button", { name: "Tezkor o'yin" }));
  fireEvent.click(await screen.findByRole("button", { name: "Orqaga" }));

  expect(await screen.findByRole("button", { name: "O'yin yaratish" })).toBeTruthy();
  expect(requests.some((r) => r.path === "/rooms/room/leave")).toBe(true);
});

test("after a quick game the player can look for another one", async () => {
  const playing = quickRoom({ status: "playing", active_game_id: "game" });
  const results = [{ user_id: 1, name: "Ali", placement: 1, score: 5 }];
  fakeServer({
    "POST /rooms/quick": [playing, quickRoom()],
    "WATCH /games/game": makeGame({ phase: "finished", results, seconds_left: null }),
    "WATCH /rooms/room": quickRoom(),
  });
  render(<App />);
  fireEvent.click(await screen.findByRole("button", { name: "Tezkor o'yin" }));

  fireEvent.click(await screen.findByRole("button", { name: "Yana o'ynash" }));

  expect(await screen.findByText("Raqib kutilmoqda…")).toBeTruthy();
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

test("a wild card as the last card needs a color while others play on", async () => {
  const requests = await openGame(
    { hand: [WILD], playable_card_ids: [WILD.id] },
    { "POST /games/game/play": makeGame() },
  );

  fireEvent.click(button("Rang tanlash"));
  fireEvent.click(button("Yashil"));

  await waitFor(() => expect(actions(requests)[0]?.body).toMatchObject({ color: "green" }));
});

test("a player without cards sees their place and watches the others", async () => {
  const [ali, vali, gani] = makeGame().players;
  await openGame({
    players: [{ ...ali!, card_count: 0, place: 2 }, { ...vali!, card_count: 0, place: 1 }, gani!],
    hand: [],
    playable_card_ids: [],
    current_player_id: 3,
    uno_pending_player_id: 3,
  });

  expect(screen.getByText("Siz 2-o'rindasiz! Navbat: Gani")).toBeTruthy();
  expect(screen.getByRole("img", { name: "1-o'rin" })).toBeTruthy();
  expect(screen.getByRole("img", { name: "2 ta karta" })).toBeTruthy();
  noButton(/Tutish/);
  noButton("Karta olish");

  const confirm = vi.spyOn(window, "confirm").mockReturnValueOnce(false);
  fireEvent.click(button("Chiqish"));
  await waitFor(() =>
    expect(confirm).toHaveBeenCalledWith("O'yindan chiqasizmi? 2-o'rin sizda qoladi."),
  );
});

test("a wild card that ends the game needs no color", async () => {
  const requests = await openGame(
    { players: makeGame().players.slice(0, 2), hand: [WILD], playable_card_ids: [WILD.id] },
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

  fireEvent.click(button(/^Karta olish,/));
  fireEvent.click(await screen.findByRole("button", { name: "Kartani qoldirish" }));

  await screen.findByText("Navbat: Vali");
  expect(actions(requests).map((r) => r.path)).toEqual(["/games/game/draw", "/games/game/pass"]);
});

test("a playable card is not compulsory: the player can draw instead", async () => {
  const requests = await openGame(
    { hand: [WILD], playable_card_ids: [WILD.id] },
    { "POST /games/game/draw": makeGame({ current_player_id: 2 }) },
  );

  fireEvent.click(button("Karta olish"));

  await screen.findByText("Navbat: Vali");
  expect(actions(requests).map((r) => r.path)).toEqual(["/games/game/draw"]);
  expect(screen.queryByRole("button", { name: "Karta olish" })).toBeNull();
});

test("calling UNO with two cards, once, shouts it", async () => {
  const play = vi.spyOn(HTMLMediaElement.prototype, "play");
  const state = { hand: [RED_5, BLUE_7], playable_card_ids: [RED_5.id] };
  const requests = await openGame(state, { "POST /games/game/uno": makeGame(state) });

  fireEvent.click(button("UNO!"));

  await waitFor(() => noButton("UNO!"));
  expect(actions(requests)).toHaveLength(1);
  expect(play).toHaveBeenCalledTimes(1);
  play.mockRestore();
});

test("calling UNO works when the phone cannot play sound", async () => {
  const play = vi.spyOn(HTMLMediaElement.prototype, "play").mockRejectedValue(new Error("muted"));
  const state = { hand: [RED_5, BLUE_7], playable_card_ids: [RED_5.id] };
  const requests = await openGame(state, { "POST /games/game/uno": makeGame(state) });

  fireEvent.click(button("UNO!"));

  await waitFor(() => noButton("UNO!"));
  expect(actions(requests)).toHaveLength(1);
  play.mockRestore();
});

test("other players' UNO calls are heard once, older ones not at all", async () => {
  const play = vi.spyOn(HTMLMediaElement.prototype, "play");
  await openGame({ last_uno_call: { sequence: 3, user_id: 2 } });
  expect(play).not.toHaveBeenCalled();

  push("/games/game", makeGame({ version: 2, last_uno_call: { sequence: 5, user_id: 2 } }));
  push("/games/game", makeGame({ version: 3, last_uno_call: { sequence: 5, user_id: 2 } }));
  expect(play).toHaveBeenCalledTimes(1);

  // Your own call already played when you pressed the button.
  push("/games/game", makeGame({ version: 4, last_uno_call: { sequence: 7, user_id: 1 } }));
  expect(play).toHaveBeenCalledTimes(1);
  play.mockRestore();
});

test("a Wild Draw Four can be answered only with another", async () => {
  const WILD_DRAW_FOUR = { id: 104, value: "wild_draw_four", color: null } as const;
  await openGame({
    pending_draw: 4,
    top_card: { id: 103, value: "wild_draw_four", color: null },
    color: "blue",
    hand: [WILD_DRAW_FOUR, RED_5],
    playable_card_ids: [WILD_DRAW_FOUR.id],
  });

  expect(screen.getByText("+4 tashlang yoki 4 ta karta oling")).toBeTruthy();
  expect(button("4 ta karta olish")).toBeTruthy();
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

  expect((button(/^Karta olish,/) as HTMLButtonElement).disabled).toBe(true);
  noButton("UNO!");
});

test("a refused action is explained", async () => {
  await openGame({}, { "POST /games/game/draw": failure(409, "not_your_turn") });

  fireEvent.click(button(/^Karta olish,/));

  expect(await screen.findByText("Navbat sizda emas.")).toBeTruthy();
});

test("a lost answer is asked for again with the same action ID", async () => {
  const requests = await openGame(
    {},
    { "POST /games/game/draw": ["offline", makeGame({ current_player_id: 2 })] },
  );

  fireEvent.click(button(/^Karta olish,/));

  expect(await screen.findByText("Navbat: Vali")).toBeTruthy();
  const [first, second] = actions(requests);
  expect(second.body).toEqual(first.body);
});

test("a lost connection is shown until it returns", async () => {
  const back = makeGame({ current_player_id: 2 });
  await openGame({}, { "WATCH /games/game": [makeGame(), "offline", back] });

  cut("/games/game");

  expect(await screen.findByText(/Aloqa uzildi/)).toBeTruthy();
  expect(await screen.findByText("Navbat: Vali", {}, { timeout: 2000 })).toBeTruthy();
  expect(screen.queryByText(/Aloqa uzildi/)).toBeNull();
});

test("a short interruption is not shown", async () => {
  const back = makeGame({ current_player_id: 2 });
  await openGame({}, { "WATCH /games/game": [makeGame(), back] });

  cut("/games/game");

  expect(screen.queryByText(/Aloqa uzildi/)).toBeNull();
  expect(await screen.findByText("Navbat: Vali")).toBeTruthy();
});

test("reconnects at once when the internet returns", async () => {
  const answers = [makeGame(), "offline" as const, "offline" as const, makeGame()];
  const requests = await openGame({}, { "WATCH /games/game": answers });
  const attempts = () => requests.filter((r) => r.method === "WATCH").length;
  cut("/games/game");
  await waitFor(() => expect(attempts()).toBe(3), { timeout: 2000 });

  window.dispatchEvent(new Event("online"));

  // The next attempt would otherwise follow after a second.
  await waitFor(() => expect(attempts()).toBe(4), { timeout: 500 });
});

test("a silent connection is replaced", async () => {
  vi.useFakeTimers({ shouldAdvanceTime: true });
  try {
    const requests = await openGame({});
    const attempts = () => requests.filter((r) => r.method === "WATCH").length;
    await vi.advanceTimersByTimeAsync(15_000);
    push("/games/game", makeGame());
    await vi.advanceTimersByTimeAsync(15_000);
    expect(attempts()).toBe(1);

    await vi.advanceTimersByTimeAsync(6_000);
    expect(attempts()).toBe(2);
  } finally {
    vi.useRealTimers();
  }
});

test("moves of others appear, but an outdated state is ignored", async () => {
  await openGame({ version: 5 });

  push("/games/game", makeGame({ version: 7, current_player_id: 3 }));
  expect(screen.getByText("Navbat: Gani")).toBeTruthy();
  push("/games/game", makeGame({ version: 6, current_player_id: 2 }));
  expect(screen.getByText("Navbat: Gani")).toBeTruthy();
});

test("a stopped game leads home with an explanation", async () => {
  await openGame({});

  cut("/games/game", 4409, "game_aborted");

  expect(await screen.findByText(/Hech kim yurmagani uchun/)).toBeTruthy();
  expect(button("O'yin yaratish")).toBeTruthy();
});

test("a player who missed too many turns is told why they are out", async () => {
  await openGame({});

  cut("/games/game", 4404, "game_not_found");

  expect(await screen.findByText(/ketma-ket 3 marta yurmasa yoki boshqalar ovoz bersa/)).toBeTruthy();
});

test("the connection gets a new session when the old one has run out", async () => {
  const requests = await openGame(
    {},
    { "WATCH /games/game": [failure(401, "unauthorized"), makeGame()] },
  );

  expect(requests.filter((r) => r.path === "/auth/telegram")).toHaveLength(2);
  expect(requests.at(-1)?.body).toEqual({ token: "token" });
});

test("an expired session is renewed without the player noticing", async () => {
  const requests = await openGame(
    {},
    { "POST /games/game/draw": [failure(401, "unauthorized"), makeGame({ current_player_id: 2 })] },
  );

  fireEvent.click(button(/^Karta olish,/));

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

const RESULTS = [
  { user_id: 2, name: "Vali", placement: 1, score: 45 },
  { user_id: 1, name: "Ali", placement: 2, score: 12 },
  { user_id: 9, name: "Sobir", placement: 3, score: 0 },
];

const FINISHED = { phase: "finished", results: RESULTS, seconds_left: null } as const;

test("friends can play again in the same room", async () => {
  await openGame(FINISHED, { "WATCH /rooms/room": makeRoom() });
  const dialog = screen.getByRole("dialog", { name: "Vali yutdi" });
  expect(within(dialog).getByText("Sobir")).toBeTruthy();
  // Those who scored show it; the last one did not.
  expect(within(dialog).getAllByText(/ochko$/).map((score) => score.textContent)).toEqual([
    "+45 ochko",
    "+12 ochko",
  ]);

  fireEvent.click(button("Qayta o'ynash"));

  expect(await screen.findByText("O'yinchilar: 2/10")).toBeTruthy();
  expect(button("O'yinni boshlash")).toBeTruthy();
});

test("a player who reads the results is taken into the next game", async () => {
  await openGame(FINISHED, {
    "WATCH /rooms/room": makeRoom(),
    "WATCH /games/next": makeGame({ id: "next" }),
  });
  await waitFor(() => expect(isWatching("/rooms/room")).toBe(true));

  push("/rooms/room", makeRoom({ status: "playing", active_game_id: "next" }));

  expect(await screen.findByText("Navbat sizda")).toBeTruthy();
  expect(screen.queryByRole("dialog")).toBeNull();
});

test("going home after a game leaves the room", async () => {
  const requests = await openGame(FINISHED, {
    "WATCH /rooms/room": makeRoom(),
    "POST /rooms/room/leave": 204,
  });

  fireEvent.click(button("Bosh sahifa"));

  expect(await screen.findByRole("button", { name: "O'yin yaratish" })).toBeTruthy();
  expect(requests.some((r) => r.path === "/rooms/room/leave")).toBe(true);
});

test("when the others have gone, a new room can be opened", async () => {
  const requests = await openGame(FINISHED, {
    "WATCH /rooms/room": failure(409, "room_closed"),
    "POST /rooms": makeRoom({ id: "new", code: "NEWCODE2" }),
    "WATCH /rooms/new": makeRoom({ id: "new", code: "NEWCODE2" }),
  });
  expect(await screen.findByText(/xona yopildi/)).toBeTruthy();

  fireEvent.click(button("Yangi xona ochish"));

  expect(await screen.findByText("NEWCODE2")).toBeTruthy();
  expect(requests.some((r) => r.path === "/rooms/room/leave")).toBe(false);
});

test("a group can play again, and anyone may start", async () => {
  const group = { mode: "group", owner_id: 2 } as const;
  await openGame(FINISHED, {
    "GET /rooms/room": makeRoom({ ...group, status: "playing", active_game_id: "game" }),
    "WATCH /rooms/room": makeRoom(group),
  });

  fireEvent.click(button("Qayta o'ynash"));

  expect(await screen.findByRole("button", { name: "O'yinni boshlash" })).toBeTruthy();
});

test("when the group's room has closed, the next one is opened in the group", async () => {
  await openGame(FINISHED, {
    "GET /rooms/room": makeRoom({ mode: "group", status: "playing", active_game_id: "game" }),
    "WATCH /rooms/room": failure(409, "room_closed"),
  });

  expect(await screen.findByText(/guruhda \/uno yuboring/)).toBeTruthy();
  noButton("Yangi xona ochish");
});

test("a Draw Two can be answered with another, or its cards drawn", async () => {
  const BLUE_DRAW_TWO = { id: 30, value: "draw_two", color: "blue" } as const;
  const requests = await openGame(
    {
      pending_draw: 4,
      top_card: { id: 31, value: "draw_two", color: "red" },
      hand: [RED_5, BLUE_DRAW_TWO],
      playable_card_ids: [BLUE_DRAW_TWO.id],
    },
    { "POST /games/game/draw": makeGame({ current_player_id: 2 }) },
  );
  expect(screen.getByText("+2 yoki +4 tashlang yoki 4 ta karta oling")).toBeTruthy();
  expect((button("Qizil 5") as HTMLButtonElement).disabled).toBe(true);
  expect((button("Ko'k +2") as HTMLButtonElement).disabled).toBe(false);

  fireEvent.click(button("4 ta karta olish"));

  await screen.findByText("Navbat: Vali");
  expect(actions(requests).map((r) => r.path)).toEqual(["/games/game/draw"]);
});

// Chat

const hello = { id: 1, user_id: 2, name: "Vali", text: "Salom" };

test("a message appears next to its author and in the chat", async () => {
  const requests = await openGame({}, { "POST /games/game/messages": 204 });
  push("/games/game", makeGame({ messages: [hello] }));
  const opponents = screen.getByRole("list", { name: "Raqiblar" });
  expect(within(opponents).getByText("Salom")).toBeTruthy();

  fireEvent.click(button("Chat, 1 ta yangi xabar"));
  const dialog = screen.getByRole("dialog", { name: "Chat" });
  expect(within(dialog).getByText("Vali")).toBeTruthy();
  const input = within(dialog).getByLabelText("Xabar") as HTMLInputElement;
  fireEvent.change(input, { target: { value: "  Qalaysiz?  " } });
  fireEvent.click(button("Yuborish"));
  await waitFor(() => expect(input.value).toBe(""));
  expect(actions(requests)[0]).toMatchObject({
    path: "/games/game/messages",
    body: { text: "Qalaysiz?" },
  });

  fireEvent.click(button("O'yinga qaytish"));
  expect(button("Chat")).toBeTruthy();
});

test("an emoji is sent with one touch and the game goes on", async () => {
  const requests = await openGame({}, { "POST /games/game/messages": 204 });
  fireEvent.click(button("Chat"));
  fireEvent.click(button("Kulgi"));

  await waitFor(() => expect(screen.queryByRole("dialog", { name: "Chat" })).toBeNull());
  expect(actions(requests)[0].body).toEqual({ text: "\u{1F602}" });

  push("/games/game", makeGame({ messages: [{ id: 2, user_id: 1, name: "Ali", text: "\u{1F602}" }] }));
  expect(screen.getByText("\u{1F602}")).toBeTruthy();
  expect(button("Chat")).toBeTruthy(); // My own message is not news.
});

test("a refused message is kept and explained", async () => {
  await openGame({}, { "POST /games/game/messages": failure(429, "too_many_messages") });
  fireEvent.click(button("Chat"));
  const input = screen.getByLabelText("Xabar") as HTMLInputElement;
  fireEvent.change(input, { target: { value: "Salom" } });
  fireEvent.click(button("Yuborish"));

  expect((await screen.findByRole("alert")).textContent).toMatch(/Juda tez/);
  expect(input.value).toBe("Salom");
});

test("old messages do not pop up, and a late answer does not remove new ones", async () => {
  await openGame({ messages: [hello] });
  expect(screen.queryByText("Salom")).toBeNull();

  const news = { ...hello, id: 2, text: "Tezroq" };
  push("/games/game", makeGame({ messages: [hello, news] }));
  push("/games/game", makeGame({ messages: [hello] }));
  expect(button("Chat, 2 ta yangi xabar")).toBeTruthy();
});

// Absent players

test("players vote to send away someone who stopped playing", async () => {
  const vote = { user_id: 2, votes: 0, needed: 2, voted: false };
  const requests = await openGame(
    { current_player_id: 2, removal_vote: vote },
    { "POST /games/game/remove": 204 },
  );

  fireEvent.click(button(/Vali o'ynamayapti. Chiqarish 0\/2/));

  await waitFor(() => expect(actions(requests)[0]?.body).toEqual({ user_id: 2 }));
  push("/games/game", makeGame({ version: 2, current_player_id: 2, removal_vote: { ...vote, votes: 1, voted: true } }));
  expect((button("Ovoz berdingiz 1/2") as HTMLButtonElement).disabled).toBe(true);
  push("/games/game", makeGame({ version: 3, current_player_id: 2 }));
  noButton(/Ovoz berdingiz|Chiqarish/);
});

test("the absent player is warned when they come back", async () => {
  await openGame({ removal_vote: { user_id: 1, votes: 1, needed: 2, voted: false } });

  expect(screen.getByRole("alert").textContent).toMatch(/ovoz bilan chiqarilasiz \(1\/2\)/);
  noButton(/Chiqarish/);
});

// Complaints

test("a complaint is sent to the admin", async () => {
  const requests = fakeServer({ "POST /complaints": [failure(429, "too_many_complaints"), 204] });
  render(<App />);
  fireEvent.click(await screen.findByRole("button", { name: "Shikoyatlar" }));
  const send = button("Yuborish") as HTMLButtonElement;
  expect(send.disabled).toBe(true);

  fireEvent.change(screen.getByRole("textbox"), { target: { value: " Vali aldayapti " } });
  fireEvent.click(send);
  // A refusal must not lose the text.
  expect(await screen.findByText(/Bir soatdan keyin/)).toBeTruthy();
  fireEvent.click(send);

  expect(await screen.findByText("Shikoyatingiz qabul qilindi. Rahmat!")).toBeTruthy();
  expect(button("O'yin yaratish")).toBeTruthy();
  expect(requests.at(-2)?.body).toEqual({ text: "Vali aldayapti" });
});

// The admin's list of users

const ADMIN_LOGIN = {
  access_token: "token", user: { id: 1, name: "Ali", photo_url: null, username: "ali" }, is_admin: true,
};
const VALI = { id: 9, name: "Vali Aliyev", photo_url: null, username: "vali", telegram_id: 22 };
const GANI = { id: 8, name: "Gani", photo_url: null, username: null, telegram_id: 33 };
const COUNTS = { started: 2, only_app: 1, others: 0 };

test("only the admin has the list of users", async () => {
  fakeServer({});
  render(<App />);

  await screen.findByRole("button", { name: "Qoidalar" });
  noButton("Foydalanuvchilar");
});

test("the admin opens someone's chat, or gets a link from the bot", async () => {
  const requests = fakeServer({
    "POST /auth/telegram": ADMIN_LOGIN,
    "GET /admin/users?group=started": { counts: COUNTS, users: [VALI] },
    "GET /admin/users?group=started&before=9": { counts: COUNTS, users: [GANI] },
    "GET /admin/users?group=only_app": { counts: COUNTS, users: [{ ...GANI, id: 7, name: "Sobir" }] },
    "POST /admin/users/8/link": 204,
  });
  const open = vi.spyOn(window, "open").mockReturnValue(null);
  render(<App />);
  fireEvent.click(await screen.findByRole("button", { name: "Foydalanuvchilar" }));

  fireEvent.click(await screen.findByRole("button", { name: /Vali Aliyev/ }));
  expect(open.mock.calls[0][0]).toBe("https://t.me/vali");

  fireEvent.click(button("Yana ko'rsatish"));
  fireEvent.click(await screen.findByRole("button", { name: /Gani/ }));
  expect(await screen.findByText(/havolani bot sizga yubordi/)).toBeTruthy();
  expect(requests.at(-1)?.path).toBe("/admin/users/8/link");
  expect(open).toHaveBeenCalledTimes(1);
  noButton("Yana ko'rsatish");

  fireEvent.click(button(/Faqat ilovada/));
  expect(await screen.findByRole("button", { name: /Sobir/ })).toBeTruthy();
  noButton(/Vali Aliyev/);
  open.mockRestore();
});

test("the button under the bot's answer opens the list, but only for the admin", async () => {
  window.history.replaceState(null, "", "/?screen=users");
  const people = { counts: COUNTS, users: [VALI] };
  fakeServer({ "POST /auth/telegram": ADMIN_LOGIN, "GET /admin/users?group=started": people });
  const { unmount } = render(<App />);
  expect(await screen.findByRole("button", { name: /Vali Aliyev/ })).toBeTruthy();
  unmount();

  openInTelegram();
  fakeServer({});
  render(<App />);
  expect(await screen.findByRole("button", { name: "O'yin yaratish" })).toBeTruthy();
  window.history.replaceState(null, "", "/");
});

// The admin's statistics

const DAYS = Array.from({ length: 30 }, (_, n) => ({
  day: new Date(Date.UTC(2026, 11, 28 - n)).toISOString().slice(0, 10), active: 9 - (n % 7), new: n, games: 0,
}));
const activity = (days: number) => ({
  days: DAYS.slice(0, days), active: days + 100, active_since: "2026-12-22", users: 321,
});
const STATS = {
  "POST /auth/telegram": ADMIN_LOGIN, "GET /admin/stats?days=7": activity(7), "GET /admin/stats?days=30": activity(30),
};
const chart = (name: string) => screen.getByRole("slider", { name: `${name}, kunni tanlash` });
const shown = (name: string) => chart(name).getAttribute("aria-valuetext");

test("the statistics start with today, and one choice of a day moves all the charts", async () => {
  fakeServer(STATS);
  render(<App />);
  fireEvent.click(await screen.findByRole("button", { name: "Statistika" }));

  expect(await screen.findByText("321")).toBeTruthy();
  expect([shown("Faol odamlar"), shown("Yangi odamlar"), shown("O'yinlar")]).toEqual([
    "bugun: 9", "bugun: 0", "bugun: 0",
  ]);
  expect(screen.getByText("107")).toBeTruthy();
  expect(screen.queryByText(/dan beri sanaladi/)).toBeNull();

  // 25 December 2026 is a Friday.
  const columns = chart("Yangi odamlar");
  vi.spyOn(columns, "getBoundingClientRect").mockReturnValue({ left: 10, width: 700 } as DOMRect);
  fireEvent(columns, new MouseEvent("pointerdown", { bubbles: true, clientX: 10 + 350 }));
  expect([shown("Faol odamlar"), shown("Yangi odamlar")]).toEqual(["Ju, 25.12: 6", "Ju, 25.12: 3"]);

  fireEvent.keyDown(chart("O'yinlar"), { key: "ArrowLeft" });
  expect(shown("Yangi odamlar")).toBe("Pa, 24.12: 4");
  fireEvent.keyDown(chart("O'yinlar"), { key: "End" });
  fireEvent.keyDown(chart("O'yinlar"), { key: "ArrowRight" });
  expect(shown("Yangi odamlar")).toBe("bugun: 0");
});

test("a month does not call days empty on which nobody was counted yet", async () => {
  window.history.replaceState(null, "", "/?screen=stats");
  fakeServer(STATS);
  render(<App />);
  fireEvent.click(await screen.findByRole("button", { name: "30 kun" }));
  window.history.replaceState(null, "", "/");

  expect(screen.getByText("130")).toBeTruthy();
  expect(screen.getByText("Faol odamlar 22.12 dan beri sanaladi.")).toBeTruthy();
  fireEvent.keyDown(chart("Faol odamlar"), { key: "Home" });
  expect(shown("Faol odamlar")).toBe("Ya, 29.11: sanalmagan");
  expect(shown("Yangi odamlar")).toBe("Ya, 29.11: 29");
  const rows = screen.getAllByRole("row", { hidden: true });
  expect(rows).toHaveLength(31);
  expect(rows[30].textContent).toBe("29.11–290");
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

test("the rules can be read from the home screen", async () => {
  fakeServer({});
  render(<App />);
  fireEvent.click(await screen.findByRole("button", { name: "Qoidalar" }));

  expect(await screen.findByRole("heading", { name: "Qoidalar" })).toBeTruthy();
  expect(screen.getByRole("img", { name: "Rang tanlash +4" })).toBeTruthy();
  expect(screen.getByText(/20 soniya/)).toBeTruthy();

  fireEvent.click(screen.getByRole("button", { name: "Orqaga" }));
  expect(await screen.findByRole("button", { name: "Qoidalar" })).toBeTruthy();
});

test("an empty leaderboard invites to play, and a failed one can be loaded again", async () => {
  fakeServer({ "GET /leaderboard": ["offline", { list: [] }] });
  render(<App />);
  fireEvent.click(await screen.findByRole("button", { name: "Reyting" }));

  fireEvent.click(await screen.findByRole("button", { name: "Qayta urinish" }));

  expect(await screen.findByText(/Birinchi bo'ling/)).toBeTruthy();
});
