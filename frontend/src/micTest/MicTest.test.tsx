import { fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";

import { MicTest } from "./MicTest";

class FakeAudioContext {
  resume = () => Promise.resolve();
}

afterEach(() => vi.unstubAllGlobals());

test.each([
  ["the player says no", { getUserMedia: () => Promise.reject(new DOMException("", "NotAllowedError")) }, /Ruxsat berilmadi/],
  ["Telegram has no microphone for apps", undefined, /mikrofon bermaydi/],
])("explains what is wrong when %s", async (_, mediaDevices, explanation) => {
  vi.stubGlobal("AudioContext", FakeAudioContext);
  vi.stubGlobal("navigator", { userAgent: "Test phone", mediaDevices });
  render(<MicTest />);

  fireEvent.click(screen.getByRole("button", { name: "Mikrofonni yoqish" }));

  expect((await screen.findByRole("alert")).textContent).toMatch(explanation);
  expect(screen.getByText("ishlamadi")).toBeTruthy();
  expect(screen.getByRole("button", { name: "Qayta urinish" })).toBeTruthy();
});
