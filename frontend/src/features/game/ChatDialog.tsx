import { useEffect, useRef, useState } from "react";

import { Button } from "../../components/Button";
import { Dialog } from "../../components/Dialog";
import type { Message } from "../../types/api";
import { EMOJI } from "./emoji";

const MAX_LENGTH = 200;

interface Props {
  messages: Message[];
  myId: number;
  /** Reminds the player of the game behind the dialog. */
  notice: string | null;
  /** Names the screen behind the dialog. */
  backLabel: string;
  /** Returns what went wrong, if anything. */
  onSend: (text: string) => Promise<string | null>;
  onClose: () => void;
}

export function ChatDialog({ messages, myId, notice, backLabel, onSend, onClose }: Props) {
  const list = useRef<HTMLUListElement>(null);
  const [text, setText] = useState("");
  const [sending, setSending] = useState(false);
  const [problem, setProblem] = useState<string | null>(null);
  const lastId = messages.at(-1)?.id;
  useEffect(() => {
    if (list.current) list.current.scrollTop = list.current.scrollHeight;
  }, [lastId]);

  async function send(message: string): Promise<boolean> {
    setSending(true);
    const problem = await onSend(message);
    setSending(false);
    setProblem(problem);
    return problem === null;
  }

  return (
    <Dialog title="Chat" atTop onClose={onClose}>
      {notice && <p className="mb-3 font-semibold">{notice}</p>}
      {messages.length === 0 ? (
        <p className="mb-4 text-muted">Hali xabar yo'q. Birinchi bo'lib yozing!</p>
      ) : (
        <ul
          ref={list}
          aria-label="Xabarlar"
          aria-live="polite"
          className="mb-4 flex max-h-[28dvh] flex-col gap-2 overflow-y-auto"
        >
          {messages.map((message) => (
            <li
              key={message.id}
              className={`max-w-[85%] rounded-xl bg-panel px-3 py-1.5 break-words select-text ${message.user_id === myId ? "self-end" : "self-start"}`}
            >
              {message.user_id !== myId && (
                <span className="block truncate text-sm text-muted">{message.name}</span>
              )}
              {message.text}
            </li>
          ))}
        </ul>
      )}
      <div className="mb-3 grid grid-cols-4 gap-2">
        {Object.entries(EMOJI).map(([emoji, name]) => (
          <button
            key={emoji}
            type="button"
            aria-label={name}
            disabled={sending}
            // The player can go on at once.
            onClick={async () => (await send(emoji)) && onClose()}
            className="min-h-11 rounded-xl bg-panel text-2xl transition-transform active:scale-90"
          >
            {emoji}
          </button>
        ))}
      </div>
      <form
        className="flex gap-2"
        onSubmit={async (event) => {
          event.preventDefault();
          if (text.trim() && !sending && (await send(text.trim()))) setText("");
        }}
      >
        <input
          aria-label="Xabar"
          placeholder="Xabar yozing"
          value={text}
          onChange={(event) => setText(event.target.value)}
          maxLength={MAX_LENGTH}
          autoComplete="off"
          enterKeyHint="send"
          // Smaller text would make an iPhone zoom in.
          className="min-h-12 min-w-0 grow rounded-xl bg-panel px-4 text-base select-text"
        />
        <Button type="submit" disabled={sending || !text.trim()} aria-label="Yuborish">
          <span aria-hidden="true">➤</span>
        </Button>
      </form>
      {problem && (
        <p role="alert" className="mt-3 text-sm">
          {problem}
        </p>
      )}
      <Button kind="plain" className="mt-3 w-full" onClick={onClose}>
        {backLabel}
      </Button>
    </Dialog>
  );
}
