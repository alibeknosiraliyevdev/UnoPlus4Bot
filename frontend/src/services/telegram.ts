// The parts of Telegram's Mini App interface that the app uses.

interface WebApp {
  initData: string;
  initDataUnsafe: { start_param?: string };
  ready(): void;
  expand(): void;
  isVersionAtLeast(version: string): boolean;
  disableVerticalSwipes(): void;
  openTelegramLink(url: string): void;
  showConfirm(message: string, callback: (confirmed: boolean) => void): void;
  BackButton: {
    show(): void;
    hide(): void;
    onClick(callback: () => void): void;
    offClick(callback: () => void): void;
  };
  HapticFeedback: {
    impactOccurred(style: "light" | "medium"): void;
    notificationOccurred(type: "success" | "warning" | "error"): void;
  };
}

declare global {
  interface Window {
    Telegram?: { WebApp: WebApp };
  }
}

function supports(version: string): WebApp | undefined {
  const app = window.Telegram?.WebApp;
  return app?.isVersionAtLeast(version) ? app : undefined;
}

export function prepareWindow(): void {
  window.Telegram?.WebApp.ready();
  window.Telegram?.WebApp.expand();
  // Otherwise scrolling the hand of cards can close the app.
  supports("7.7")?.disableVerticalSwipes();
}

/** Signed by Telegram. Empty outside Telegram. */
export function getInitData(): string {
  return window.Telegram?.WebApp.initData ?? "";
}

/** The room code, if the app was opened by an invitation. */
export function getInvitationCode(): string | null {
  return window.Telegram?.WebApp.initDataUnsafe.start_param ?? null;
}

/** The admin's screen that a button under the bot's message asks for. */
export function getRequestedScreen(): "users" | "stats" | null {
  const name = new URLSearchParams(window.location.search).get("screen");
  return name === "users" || name === "stats" ? name : null;
}

export function shareLink(link: string, text: string): void {
  openLink(`https://t.me/share/url?url=${encodeURIComponent(link)}&text=${encodeURIComponent(text)}`);
}

export const openChat = (username: string) => openLink(`https://t.me/${username}`);

function openLink(url: string): void {
  const app = supports("6.1");
  if (app) app.openTelegramLink(url);
  else window.open(url, "_blank", "noopener");
}

export function confirmAction(message: string): Promise<boolean> {
  const app = supports("6.2");
  if (!app) return Promise.resolve(window.confirm(message));
  return new Promise((resolve) => app.showConfirm(message, resolve));
}

export function vibrate(kind: "tap" | "turn" | "error"): void {
  const haptics = supports("6.1")?.HapticFeedback;
  if (kind === "tap") haptics?.impactOccurred("light");
  else haptics?.notificationOccurred(kind === "turn" ? "success" : "error");
}

/** Show Telegram's back button. Returns a function that removes it. */
export function showBackButton(onBack: () => void): () => void {
  const button = supports("6.1")?.BackButton;
  if (!button) return () => {};
  button.onClick(onBack);
  button.show();
  return () => {
    button.offClick(onBack);
    button.hide();
  };
}
