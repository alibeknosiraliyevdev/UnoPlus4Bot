/**
 * Sounds made in the browser, so no audio files are downloaded.
 *
 * Telegram on some phones has no speech synthesis or no Web Audio, so each part is optional and
 * a missing one never stops the game.
 */

type AudioContextClass = typeof AudioContext;

let context: AudioContext | null = null;

function audio(): AudioContext | null {
  const Context: AudioContextClass | undefined =
    window.AudioContext ??
    (window as unknown as { webkitAudioContext?: AudioContextClass }).webkitAudioContext;
  if (!Context) return null;
  context ??= new Context();
  void context.resume();
  return context;
}

/** A short rising fanfare ending on a long note. */
function fanfare(ctx: AudioContext) {
  const notes = [523.25, 659.25, 783.99, 1046.5]; // C5 E5 G5 C6
  notes.forEach((frequency, i) => {
    const start = ctx.currentTime + i * 0.09;
    const length = i === notes.length - 1 ? 0.7 : 0.12;
    const oscillator = ctx.createOscillator();
    const gain = ctx.createGain();
    oscillator.type = "triangle";
    oscillator.frequency.value = frequency;
    gain.gain.setValueAtTime(0.0001, start);
    gain.gain.exponentialRampToValueAtTime(0.3, start + 0.02);
    gain.gain.exponentialRampToValueAtTime(0.0001, start + length);
    oscillator.connect(gain).connect(ctx.destination);
    oscillator.start(start);
    oscillator.stop(start + length + 0.05);
  });
}

function say(text: string) {
  const speech = window.speechSynthesis as SpeechSynthesis | undefined;
  if (!speech || typeof SpeechSynthesisUtterance === "undefined") return;
  const utterance = new SpeechSynthesisUtterance(text);
  // Spanish and Italian voices say "uno" the way the game is called.
  const voice = speech.getVoices().find((v) => /^(es|it)\b/i.test(v.lang));
  if (voice) utterance.voice = voice;
  utterance.lang = voice?.lang ?? "es-ES";
  utterance.rate = 0.6;
  utterance.pitch = 1.3;
  speech.cancel();
  speech.speak(utterance);
}

/** Shout UNO for the player who pressed the button. Call it from the click itself. */
export function shoutUno() {
  try {
    const ctx = audio();
    if (ctx) fanfare(ctx);
  } catch {
    // No sound: the game goes on.
  }
  try {
    say("¡Unooo!");
  } catch {
    // No voice: the fanfare is enough.
  }
}
