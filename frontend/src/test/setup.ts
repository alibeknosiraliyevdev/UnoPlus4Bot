import { cleanup } from "@testing-library/react";
import { afterEach } from "vitest";

// jsdom does not implement modal dialogs.
HTMLDialogElement.prototype.showModal ??= function (this: HTMLDialogElement) {
  this.open = true;
};
HTMLDialogElement.prototype.close ??= function (this: HTMLDialogElement) {
  this.open = false;
};

// jsdom does not play media.
HTMLMediaElement.prototype.play = () => Promise.resolve();

afterEach(cleanup);
