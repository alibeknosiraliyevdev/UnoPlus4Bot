import { act, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { beforeEach, expect, test, vi } from "vitest";

import App from "./App";
import type { Call, CallEvents } from "./services/voice";
import { useVoice } from "./store/voice";
import { cut, failure, fakeServer, makeGame, makeRoom, openInTelegram, push, USER } from "./test/server";

/** Stands in for LiveKit. */
const line = vi.hoisted(() => ({
  open: vi.fn<(url: string, token: string, events: CallEvents) => Promise<Call>>(),
}));
vi.mock("./services/voice", () => ({ openCall: line.open }));

let events: CallEvents;
let call: { [Name in keyof Call]: ReturnType<typeof vi.fn> };

const LOGIN = { access_token: "token", user: USER, voice_chat: true };
const VOICE = { "POST /rooms/room/voice": { url: "wss://voice", token: "pass" } };
const TOLD = { method: "POST", body: { text: "🎤 Ovozdaman" } };
const joinButton = () => screen.getByRole("button", { name: "Ovozli chatga qo'shilish" });
const microphone = () => screen.findByRole("button", { name: "Mikrofon" });

beforeEach(() => {
  openInTelegram();
  useVoice.getState().leave();
  call = {
    setMicrophone: vi.fn(() => Promise.resolve()),
    setMuted: vi.fn(),
    unblock: vi.fn(() => Promise.resolve()),
    close: vi.fn(),
  };
  line.open.mockReset().mockImplementation(async (_url, _token, given) => {
    events = given;
    return call as unknown as Call;
  });
});

async function openLobby(answers: Parameters<typeof fakeServer>[0] = {}, room = makeRoom()) {
  const requests = fakeServer({
    "POST /auth/telegram": LOGIN,
    "POST /rooms": room,
    "WATCH /rooms/room": room,
    "POST /rooms/room/messages": 204,
    ...VOICE,
    ...answers,
  });
  render(<App />);
  fireEvent.click(await screen.findByRole("button", { name: "O'yin yaratish" }));
  await screen.findByText(/O'yinchilar:/);
  return requests;
}

test("friends join, are told about it once, and turn the microphone on and off", async () => {
  const requests = await openLobby();
  expect(line.open).not.toHaveBeenCalled();

  fireEvent.click(joinButton());

  await waitFor(async () => expect((await microphone()).getAttribute("aria-pressed")).toBe("true"));
  expect(line.open.mock.calls[0].slice(0, 2)).toEqual(["wss://voice", "pass"]);
  fireEvent.click(await microphone());
  await waitFor(async () =>
    expect((await microphone()).getAttribute("aria-pressed")).toBe("false"),
  );
  expect(call.setMicrophone.mock.calls).toEqual([[true], [false]]);

  fireEvent.click(screen.getByRole("button", { name: "Ovozli chatda 1 kishi" }));
  fireEvent.click(screen.getByRole("button", { name: "Ovozli chatdan chiqish" }));
  expect(call.close).toHaveBeenCalledOnce();
  fireEvent.click(joinButton());
  await microphone();
  expect(requests.filter((request) => request.path === "/rooms/room/messages")).toMatchObject([TOLD]);
});

test("shows who is there and lets the player stop hearing someone", async () => {
  await openLobby();
  fireEvent.click(joinButton());
  await microphone();
  act(() => {
    events.onPeople([2]);
    events.onSpeaking([2]);
  });

  fireEvent.click(screen.getByRole("button", { name: "Ovozli chatda 2 kishi" }));
  const dialog = within(screen.getByRole("dialog", { name: "Ovozli chat" }));
  expect(dialog.getByText("gapiryapti")).toBeTruthy();
  fireEvent.click(dialog.getByRole("button", { name: "Valini eshitmaslik" }));

  expect(call.setMuted).toHaveBeenLastCalledWith(2, true);
  expect(dialog.getByText("eshitilmaydi")).toBeTruthy();
  fireEvent.click(dialog.getByRole("button", { name: "Valini eshitish" }));
  expect(call.setMuted).toHaveBeenLastCalledWith(2, false);
});

test("the talk goes on into the game and stays within reach at its end", async () => {
  await openLobby({ "WATCH /games/game": makeGame() });
  fireEvent.click(joinButton());
  await microphone();

  push("/rooms/room", makeRoom({ status: "playing", active_game_id: "game" }));
  expect(await screen.findByText("Navbat sizda")).toBeTruthy();
  expect(await microphone()).toBeTruthy();

  const results = [
    { user_id: 1, name: "Ali", placement: 1, score: 5 },
    { user_id: 2, name: "Vali", placement: 2, score: 0 },
  ];
  push("/games/game", makeGame({ version: 2, phase: "finished", results, seconds_left: null }));
  const dialog = within(await screen.findByRole("dialog", { name: "Siz yutdingiz!" }));
  expect(dialog.getByRole("button", { name: "Mikrofon" })).toBeTruthy();
  expect(call.close).not.toHaveBeenCalled();
});

test("whoever is sent away from the room stops talking", async () => {
  await openLobby();
  fireEvent.click(joinButton());
  await microphone();

  cut("/rooms/room", 4403, "removed_from_room");

  expect(await screen.findByText(/sizni bu xonadan chiqardi/)).toBeTruthy();
  expect(call.close).toHaveBeenCalledOnce();
});

test("leaving while the connection is made does not leave the microphone on", async () => {
  let connect = () => {};
  line.open.mockImplementation(
    () => new Promise((resolve) => (connect = () => resolve(call as unknown as Call))),
  );
  await openLobby();
  fireEvent.click(joinButton());
  await waitFor(() => expect(line.open).toHaveBeenCalled());

  fireEvent.click(screen.getByRole("button", { name: "Orqaga" }));
  await act(async () => connect());

  expect(call.close).toHaveBeenCalledOnce();
  expect(call.setMicrophone).not.toHaveBeenCalled();
});

test("without permission for the microphone the player still listens", async () => {
  call.setMicrophone.mockRejectedValue(new DOMException("", "NotAllowedError"));
  await openLobby();
  fireEvent.click(joinButton());

  expect(await screen.findByText(/Mikrofonga ruxsat berilmadi.*faqat eshitasiz/)).toBeTruthy();
  expect((await microphone()).getAttribute("aria-pressed")).toBe("false");
});

test("trouble with the connection is explained and can be tried again", async () => {
  line.open.mockRejectedValueOnce(new Error("quota"));
  await openLobby();
  fireEvent.click(joinButton());
  expect(await screen.findByText(/O'yin davom etadi/)).toBeTruthy();

  fireEvent.click(joinButton());
  await microphone();
  act(() => events.onLost());

  expect(await screen.findByText(/Ovozli chat uzildi/)).toBeTruthy();
  expect(joinButton()).toBeTruthy();
});

test("offers to play the sound when the phone holds it back", async () => {
  await openLobby();
  fireEvent.click(joinButton());
  await microphone();
  act(() => events.onBlocked(true));

  fireEvent.click(screen.getByRole("button", { name: "Eshitish" }));

  expect(call.unblock).toHaveBeenCalledOnce();
});

test("is hidden when the server has none", async () => {
  await openLobby({ "POST /auth/telegram": { ...LOGIN, voice_chat: false } });
  expect(screen.queryByRole("button", { name: /Ovozli/ })).toBeNull();
});

test("a refusal by the server is explained", async () => {
  await openLobby({ "POST /rooms/room/voice": failure(409, "room_closed") });
  fireEvent.click(joinButton());
  expect(await screen.findByText("Bu xona yopilgan.")).toBeTruthy();
});

test("strangers in a quick room have no voice chat", async () => {
  const room = makeRoom({ mode: "quick" });
  fakeServer({ "POST /auth/telegram": LOGIN, "POST /rooms/quick": room, "WATCH /rooms/room": room });
  render(<App />);
  fireEvent.click(await screen.findByRole("button", { name: "Tezkor o'yin" }));
  await screen.findByText(/O'yinchilar:/);

  expect(screen.queryByRole("button", { name: /Ovozli/ })).toBeNull();
});
