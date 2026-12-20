import unoSound from "../assets/sounds/uno.mp3";

let uno: HTMLAudioElement | null = null;

/** Load the UNO shout ahead, so it plays at once when someone calls. */
export function prepareSounds() {
  try {
    uno ??= new Audio(unoSound);
    uno.preload = "auto";
  } catch {
    // No audio: the game goes on without sound.
  }
}

/** Play the UNO shout. Phones allow it once the player has touched the page. */
export function shoutUno() {
  try {
    prepareSounds();
    if (!uno) return;
    uno.currentTime = 0;
    void uno.play()?.catch(() => undefined);
  } catch {
    // No audio: the game goes on without sound.
  }
}
