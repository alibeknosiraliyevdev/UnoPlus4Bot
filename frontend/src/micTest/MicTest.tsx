import { useEffect, useRef, useState } from "react";

import unoSound from "../assets/sounds/uno.mp3";
import { Button } from "../components/Button";
import { callMyself, close, openMicrophone, record, watchLevel } from "./audio";

type Result = "waiting" | "running" | "ok" | "failed";

const CHECKS = {
  permission: "Mikrofonga ruxsat",
  voice: "Mikrofon ovozni eshitdi",
  call: "Jonli aloqa (WebRTC)",
  recording: "O'z ovozingiz eshitildi",
  sound: "Mikrofon yoniq paytda UNO ovozi",
};
type Check = keyof typeof CHECKS;

const RESULTS: Record<Result, string> = {
  waiting: "kutilmoqda",
  running: "tekshirilmoqda",
  ok: "ishladi",
  failed: "ishlamadi",
};
const COLORS: Record<Result, string> = {
  waiting: "text-muted",
  running: "text-muted",
  ok: "font-semibold text-green",
  failed: "font-semibold text-red",
};

const PROBLEMS: Record<string, string> = {
  NotAllowedError:
    "Ruxsat berilmadi. Telefon sozlamalarida Telegram uchun mikrofonni yoqing va sahifani qayta oching.",
  NotFoundError: "Mikrofon topilmadi.",
  NotReadableError: "Mikrofon band. Qo'ng'iroq yoki boshqa ilovani yoping va qayta urining.",
  NotSupportedError: "Bu qurilmadagi Telegram mini ilovalarga mikrofon bermaydi.",
  TimeoutError: "Telefon ruxsat so'roviga javob bermadi.",
};

const VOICE_LEVEL = 0.08;
const RECORD_SECONDS = 4;

/** Which phone and Telegram this is, for the screenshot. */
function describeDevice(): string {
  const app = window.Telegram?.WebApp as { platform?: string; version?: string } | undefined;
  return `Telegram: ${app?.platform ?? "yo'q"} ${app?.version ?? ""}. ${navigator.userAgent}`;
}

export function MicTest() {
  const [results, setResults] = useState<Partial<Record<Check, Result>>>({});
  const [stream, setStream] = useState<MediaStream | null>(null);
  const [problem, setProblem] = useState<string | null>(null);
  const [recording, setRecording] = useState<string | null>(null);
  /** A sound was played, and only the person can say whether it was heard. */
  const [question, setQuestion] = useState<"recording" | "sound" | null>(null);
  const [level, setLevel] = useState(0);
  const context = useRef<AudioContext | null>(null);

  const report = (check: Check, result: Result) =>
    setResults((before) => ({ ...before, [check]: result }));

  useEffect(() => {
    if (!stream || !context.current) return;
    const stopWatching = watchLevel(context.current, stream, (loudness) => {
      setLevel(loudness);
      if (loudness > VOICE_LEVEL) report("voice", "ok");
    });
    return () => {
      stopWatching();
      close(stream);
    };
  }, [stream]);

  async function start() {
    setProblem(null);
    setResults({ permission: "running" });
    try {
      // Phones start sound only while a tap is being handled, so before waiting for anything.
      context.current ??= new AudioContext();
      void context.current.resume();
      const opened = await openMicrophone();
      setStream(opened);
      setResults({ permission: "ok", voice: "running", call: "running" });
      report("call", (await callMyself(opened).catch(() => false)) ? "ok" : "failed");
    } catch (error) {
      const { name } = error as DOMException;
      report("permission", "failed");
      setProblem(PROBLEMS[name] ?? `Kutilmagan xato: ${name}`);
    }
  }

  async function recordVoice() {
    if (!stream) return;
    report("recording", "running");
    try {
      setRecording(await record(stream, RECORD_SECONDS));
    } catch {
      report("recording", "failed");
    }
  }

  async function play(address: string, check: "recording" | "sound") {
    report(check, "running");
    try {
      await new Audio(address).play();
      setQuestion(check);
    } catch {
      report(check, "failed");
    }
  }

  function answer(heard: boolean) {
    if (question) report(question, heard ? "ok" : "failed");
    setQuestion(null);
  }

  const isDone = (check: Check) => results[check] === "ok" || results[check] === "failed";
  const isRecording = results.recording === "running" && !recording;

  return (
    <main className="mx-auto flex min-h-dvh max-w-md flex-col gap-5 p-4 pb-[max(1rem,env(safe-area-inset-bottom))]">
      <h1 className="font-display text-2xl">Mikrofon sinovi</h1>
      <p>
        Ovozli chat shu telefonda ishlashini tekshiramiz. Ovozingiz hech qayerga yuborilmaydi va
        saqlanmaydi.
      </p>

      <ul className="divide-y divide-panel">
        {Object.entries(CHECKS).map(([check, label]) => {
          const result = results[check as Check] ?? "waiting";
          return (
            <li key={check} className="flex justify-between gap-3 py-2">
              <span>{label}</span>
              <span className={COLORS[result]}>{RESULTS[result]}</span>
            </li>
          );
        })}
      </ul>

      {problem && <p role="alert">{problem}</p>}

      {stream && (
        <div className="flex flex-col gap-2">
          <p>{results.voice === "ok" ? "Ovozingiz kelyapti." : "Biror narsa deng, chiziq qimirlashi kerak."}</p>
          <div className="h-3 overflow-hidden rounded-full bg-panel">
            <div className="h-full bg-green" style={{ width: `${level * 100}%` }} />
          </div>
        </div>
      )}

      {!stream && (
        <Button disabled={results.permission === "running"} onClick={start}>
          {results.permission === "failed" ? "Qayta urinish" : "Mikrofonni yoqish"}
        </Button>
      )}
      {stream && question && (
        <div className="flex flex-col gap-2">
          <p>{question === "sound" ? "UNO ovozi eshitildimi?" : "O'z ovozingiz eshitildimi?"}</p>
          <div className="grid grid-cols-2 gap-2">
            <Button onClick={() => answer(true)}>Ha</Button>
            <Button kind="plain" onClick={() => answer(false)}>
              Yo'q
            </Button>
          </div>
        </div>
      )}
      {stream && !question && !isDone("recording") && (
        recording ? (
          <Button onClick={() => play(recording, "recording")}>Yozuvni eshitish</Button>
        ) : (
          <Button disabled={isRecording} onClick={recordVoice}>
            {isRecording ? "Gapiring, yozilmoqda" : `${RECORD_SECONDS} soniya ovoz yozish`}
          </Button>
        )
      )}
      {stream && !question && isDone("recording") && !isDone("sound") && (
        <Button onClick={() => play(unoSound, "sound")}>UNO ovozini eshitish</Button>
      )}
      {(Object.keys(CHECKS) as Check[]).every(isDone) && (
        <p className="font-semibold">Sinov tugadi. Shu ekranni skrinshot qilib yuboring.</p>
      )}

      <p className="mt-auto text-xs break-words text-muted">{describeDevice()}</p>
    </main>
  );
}
