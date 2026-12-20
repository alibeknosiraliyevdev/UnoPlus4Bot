import { useCallback } from "react";

import { Avatar } from "../components/Avatar";
import { Page } from "../components/Page";
import { Failure, Loading } from "../components/Status";
import { useLoaded } from "../hooks/useLoaded";
import { getLeaderboard } from "../services/api";
import { useApp } from "../store/app";

export function Leaderboard() {
  const { me, go } = useApp();
  const loaded = useLoaded(getLeaderboard);
  const back = useCallback(() => go({ name: "home" }), [go]);

  return (
    <Page title="Reyting" onBack={back}>
      {loaded.status === "loading" && <Loading />}
      {loaded.status === "failed" && <Failure message={loaded.message} onRetry={loaded.retry} />}
      {loaded.status === "ready" && loaded.data.length === 0 && (
        <p className="text-muted">Hali hech kim o'yinni tugatmagan. Birinchi bo'ling!</p>
      )}
      {loaded.status === "ready" && (
        <ol className="flex flex-col gap-1">
          {loaded.data.map(({ place, user, statistics }) => (
            <li
              key={user.id}
              className={`flex items-center gap-3 rounded-xl p-2 ${user.id === me?.id ? "bg-panel" : ""}`}
            >
              <span className="w-8 text-center font-display text-lg">{place}</span>
              <Avatar user={user} />
              <span className="min-w-0 grow truncate">{user.name}</span>
              <span className="shrink-0 text-right text-sm">
                <span className="block font-semibold">{statistics.wins} g'alaba</span>
                <span className="text-muted">{statistics.total_score} ochko</span>
              </span>
            </li>
          ))}
        </ol>
      )}
    </Page>
  );
}
