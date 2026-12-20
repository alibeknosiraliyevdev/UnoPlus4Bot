import { useCallback } from "react";

import { Avatar } from "../components/Avatar";
import { Page } from "../components/Page";
import { Failure, Loading } from "../components/Status";
import { useLoaded } from "../hooks/useLoaded";
import { getHistory, getStatistics } from "../services/api";
import { useApp } from "../store/app";

const load = () => Promise.all([getStatistics(), getHistory()]);

function formatDate(text: string): string {
  const date = new Date(text);
  const pad = (number: number) => String(number).padStart(2, "0");
  return `${pad(date.getDate())}.${pad(date.getMonth() + 1)}.${date.getFullYear()}`;
}

function Results({ data: [stats, history] }: { data: Awaited<ReturnType<typeof load>> }) {
  const rows: [string, string | number][] = [
    ["O'yinlar", stats.games_played],
    ["G'alabalar", stats.wins],
    ["Mag'lubiyatlar", stats.losses],
    ["G'alaba ulushi", `${Math.round(stats.win_rate * 100)}%`],
    ["Ochko", stats.total_score],
  ];
  return (
    <>
      <dl className="divide-y divide-panel">
        {rows.map(([label, value]) => (
          <div key={label} className="flex items-baseline justify-between py-2">
            <dt>{label}</dt>
            <dd className="font-display text-lg">{value}</dd>
          </div>
        ))}
      </dl>
      <section>
        <h2 className="mb-2 font-semibold">Oxirgi o'yinlar</h2>
        {history.length === 0 && (
          <p className="text-muted">Hali o'yin yo'q. Do'stlaringizni chaqirib, birinchisini boshlang.</p>
        )}
        <ul className="divide-y divide-panel">
          {history.map((game) => (
            <li key={game.game_id} className="flex justify-between gap-3 py-2">
              <span>
                {game.placement === 1 ? "G'alaba" : `${game.placement}-o'rin`}{" "}
                <span className="text-muted">({game.player_count} o'yinchi)</span>
              </span>
              <span className="text-muted">{formatDate(game.finished_at)}</span>
            </li>
          ))}
        </ul>
      </section>
    </>
  );
}

export function Profile() {
  const { me, go } = useApp();
  const loaded = useLoaded(load);
  const back = useCallback(() => go({ name: "home" }), [go]);
  if (!me) return null;

  return (
    <Page title="Profil" onBack={back}>
      <div className="flex items-center gap-4">
        <Avatar user={me} className="size-16 text-2xl" />
        <div className="min-w-0">
          <p className="truncate text-lg font-semibold">{me.name}</p>
          {me.username && <p className="truncate text-muted">@{me.username}</p>}
        </div>
      </div>
      {loaded.status === "loading" && <Loading />}
      {loaded.status === "failed" && <Failure message={loaded.message} onRetry={loaded.retry} />}
      {loaded.status === "ready" && <Results data={loaded.data} />}
    </Page>
  );
}
