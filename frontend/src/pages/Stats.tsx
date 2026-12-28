import { useCallback, useState } from "react";

import { Page } from "../components/Page";
import { Failure, Loading } from "../components/Status";
import { DayChart, shortDate } from "../features/stats/DayChart";
import { useLoaded } from "../hooks/useLoaded";
import { getActivity } from "../services/api";
import { useApp } from "../store/app";
import type { Activity } from "../types/api";

const PERIODS = [7, 30];
// All at once, so that changing the period does not wait for the server.
const load = () => Promise.all(PERIODS.map(getActivity));

const sum = (numbers: number[]) => numbers.reduce((total, number) => total + number, 0);

function Charts({ activity }: { activity: Activity }) {
  const days = [...activity.days].reverse();
  const last = days.length - 1;
  const [date, setDate] = useState<string | null>(null);
  const found = days.findIndex((day) => day.day === date);
  const since = activity.active_since;
  const isCounted = (day: string) => since !== null && day >= since;
  const shared = {
    // One day for all the charts, today unless another is chosen.
    selected: found < 0 ? last : found,
    onSelect: (index: number) => setDate(days[index].day),
  };

  return (
    <>
      <DayChart
        title="Faol odamlar"
        hint="botga yozgan yoki ilovani ochgan"
        color="var(--color-table-red)"
        days={days.map(({ day, active }) => ({ date: day, value: isCounted(day) ? active : null }))}
        total={activity.active}
        {...shared}
      />
      <DayChart
        title="Yangi odamlar"
        hint="birinchi marta kelgan"
        color="var(--color-table-blue)"
        days={days.map((day) => ({ date: day.day, value: day.new }))}
        total={sum(days.map((day) => day.new))}
        {...shared}
      />
      <DayChart
        title="O'yinlar"
        hint="shu kuni boshlangan"
        color="var(--color-table-green)"
        days={days.map((day) => ({ date: day.day, value: day.games }))}
        total={sum(days.map((day) => day.games))}
        {...shared}
      />
      {since && days[0].day < since && (
        <p className="text-sm text-muted">Faol odamlar {shortDate(since)} dan beri sanaladi.</p>
      )}
      <details>
        <summary className="min-h-11 cursor-pointer py-2 font-semibold">Jadval</summary>
        <table className="w-full text-right tabular-nums">
          <thead className="text-sm text-muted">
            <tr>
              <th className="py-2 text-left font-normal">Kun</th>
              <th className="font-normal">Faol</th>
              <th className="font-normal">Yangi</th>
              <th className="font-normal">O'yin</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-panel">
            {activity.days.map((day) => (
              <tr key={day.day}>
                <th className="py-2 text-left font-normal">{shortDate(day.day)}</th>
                <td>{isCounted(day.day) ? day.active : "–"}</td>
                <td>{day.new}</td>
                <td>{day.games}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </>
  );
}

/** For the admin: how many people come and play, day by day. */
export function Stats() {
  const go = useApp((state) => state.go);
  const [period, setPeriod] = useState(0);
  const loaded = useLoaded(load);
  const back = useCallback(() => go({ name: "home" }), [go]);

  return (
    <Page title="Statistika" onBack={back}>
      {loaded.status === "loading" && <Loading />}
      {loaded.status === "failed" && <Failure message={loaded.message} onRetry={loaded.retry} />}
      {loaded.status === "ready" && (
        <>
          <p className="flex items-baseline justify-between gap-3">
            Jami foydalanuvchilar
            <span className="font-display text-2xl">{loaded.data[period].users}</span>
          </p>
          <div className="grid grid-cols-2 gap-1 rounded-xl bg-panel p-1">
            {PERIODS.map((days, index) => (
              <button
                key={days}
                type="button"
                aria-pressed={index === period}
                onClick={() => setPeriod(index)}
                className={`min-h-11 rounded-lg ${index === period ? "bg-page font-semibold" : "text-muted"}`}
              >
                {days} kun
              </button>
            ))}
          </div>
          <Charts activity={loaded.data[period]} />
          <p className="text-sm text-muted">Kunlar O'zbekiston vaqti bilan hisoblanadi.</p>
        </>
      )}
    </Page>
  );
}
