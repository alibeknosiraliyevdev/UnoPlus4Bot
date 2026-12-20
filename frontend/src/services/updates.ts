import { ApiError, ConnectionError, getToken, signIn } from "./api";

// The server repeats the state every 10 seconds, so a longer silence means a dead connection.
const MAX_SILENCE = 20_000;
const MAX_DELAY = 5_000;

interface Listener<T> {
  onState(state: T): void;
  /** The connection was lost. It is being restored, and then `onState` is called. */
  onLost(): void;
  /** The server refused for good, for example because the player is no longer in the room. */
  onRefused(error: ApiError): void;
}

/** Receive a room or game after each change, until the returned function is called. */
export function watch<T>(path: string, listener: Listener<T>): () => void {
  let socket: WebSocket | null = null;
  let timer: ReturnType<typeof setTimeout>;
  let failures = 0;
  let stopped = false;

  function stop() {
    stopped = true;
    clearTimeout(timer);
    document.removeEventListener("visibilitychange", hurry);
    window.removeEventListener("online", hurry);
    drop();
  }

  /** Forget the current connection, so that nothing it still reports is used. */
  function drop() {
    const old = socket;
    socket = null;
    old?.close();
  }

  function connect() {
    drop();
    clearTimeout(timer);
    const current = new WebSocket(`${location.origin.replace(/^http/, "ws")}/ws/v1${path}`);
    socket = current;
    timer = setTimeout(retry, MAX_SILENCE);
    current.onopen = () => current.send(JSON.stringify({ token: getToken() }));
    current.onmessage = (event) => {
      if (socket !== current) return;
      failures = 0;
      clearTimeout(timer);
      timer = setTimeout(retry, MAX_SILENCE);
      listener.onState(JSON.parse(event.data));
    };
    current.onclose = (event) => {
      if (socket !== current) return;
      if (event.code === 4401) void renewSession();
      else if (event.code > 4401 && event.code < 4500) refuse(new ApiError(event.reason));
      else retry();
    };
  }

  function refuse(error: ApiError) {
    stop();
    listener.onRefused(error);
  }

  function retry() {
    drop();
    clearTimeout(timer);
    failures += 1;
    // The first attempt follows at once, and the player need not know.
    if (failures > 1) listener.onLost();
    timer = setTimeout(connect, failures > 1 ? Math.min(500 * 2 ** (failures - 2), MAX_DELAY) : 0);
  }

  async function renewSession() {
    drop();
    clearTimeout(timer);
    try {
      await signIn();
      if (!stopped) retry();
    } catch (error) {
      if (stopped) return;
      if (error instanceof ConnectionError) retry();
      else refuse(error as ApiError);
    }
  }

  /** The app is visible or online again: do not wait for the next attempt. */
  function hurry() {
    if (!document.hidden && !socket) connect();
  }

  document.addEventListener("visibilitychange", hurry);
  window.addEventListener("online", hurry);
  connect();
  return stop;
}
