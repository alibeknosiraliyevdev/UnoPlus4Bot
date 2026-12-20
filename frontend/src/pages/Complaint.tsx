import { useCallback, useState } from "react";

import { Button } from "../components/Button";
import { Page } from "../components/Page";
import { useApp } from "../store/app";

const MAX_LENGTH = 1000;

export function Complaint() {
  const { busy, go, sendComplaint } = useApp();
  const [text, setText] = useState("");
  const back = useCallback(() => go({ name: "home" }), [go]);

  return (
    <Page title="Shikoyatlar" onBack={back}>
      <form
        className="flex flex-col gap-4"
        onSubmit={(event) => {
          event.preventDefault();
          void sendComplaint(text.trim());
        }}
      >
        <label htmlFor="complaint">Nima bo'lganini yozing. Xabaringizni admin o'qiydi.</label>
        <textarea
          id="complaint"
          value={text}
          onChange={(event) => setText(event.target.value)}
          maxLength={MAX_LENGTH}
          rows={7}
          className="resize-none rounded-xl bg-panel p-4 text-text select-text"
        />
        <Button type="submit" disabled={busy || !text.trim()}>
          Yuborish
        </Button>
      </form>
    </Page>
  );
}
