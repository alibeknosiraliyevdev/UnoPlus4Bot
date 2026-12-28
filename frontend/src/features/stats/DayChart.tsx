import type { KeyboardEvent, PointerEvent } from "react";

export interface Day {
  date: string;
  /** Null if it was not counted yet. */
  value: number | null;
}

interface Props {
  title: string;
  hint: string;
  /** A background on which white is easy to read. */
  color: string;
  /** The oldest first. The last one is today. */
  days: Day[];
  /** For all the days together. */
  total: number;
  selected: number;
  onSelect: (index: number) => void;
}

const WEEKDAYS = ["Ya", "Du", "Se", "Ch", "Pa", "Ju", "Sh"];

export function shortDate(date: string): string {
  const [, month, day] = date.split("-");
  return `${day}.${month}`;
}

function weekday(date: string): string {
  const [year, month, day] = date.split("-").map(Number);
  return WEEKDAYS[new Date(year, month - 1, day).getDay()];
}

/** One number a day. Touching or sliding over the columns picks the day to read. */
export function DayChart({ title, hint, color, days, total, selected, onSelect }: Props) {
  const last = days.length - 1;
  const highest = Math.max(...days.map((day) => day.value ?? 0));
  const day = days[selected];
  const dayName = selected === last ? "bugun" : `${weekday(day.date)}, ${shortDate(day.date)}`;
  const value = day.value ?? "–";

  function pick(event: PointerEvent<HTMLDivElement>) {
    const { left, width } = event.currentTarget.getBoundingClientRect();
    if (!width) return;
    const index = Math.floor(((event.clientX - left) / width) * days.length);
    onSelect(Math.min(last, Math.max(0, index)));
  }

  function pickByKey(event: KeyboardEvent) {
    const steps: Record<string, number> = {
      ArrowLeft: selected - 1, ArrowRight: selected + 1, Home: 0, End: last,
    };
    const index = steps[event.key];
    if (index === undefined) return;
    event.preventDefault();
    onSelect(Math.min(last, Math.max(0, index)));
  }

  return (
    <section className="rounded-2xl p-4 text-white" style={{ backgroundColor: color }}>
      <div className="flex items-start justify-between gap-3">
        <div className="min-w-0">
          <h2 className="font-semibold">{title}</h2>
          <p className="text-sm text-white/80">{hint}</p>
        </div>
        <p className="shrink-0 text-right text-sm text-white/80">
          {days.length} kunda
          <span className="block text-base font-semibold text-white">{total}</span>
        </p>
      </div>
      <p className="mt-2 flex items-baseline gap-2">
        <span className="font-display text-4xl">{value}</span>
        <span className="text-sm text-white/80">{dayName}</span>
      </p>

      <div
        role="slider"
        tabIndex={0}
        aria-label={`${title}, kunni tanlash`}
        aria-valuemin={0}
        aria-valuemax={last}
        aria-valuenow={selected}
        aria-valuetext={`${dayName}: ${day.value ?? "sanalmagan"}`}
        onPointerDown={pick}
        onPointerMove={pick}
        onKeyDown={pickByKey}
        className="mt-2 cursor-pointer touch-pan-y rounded"
      >
        <p className="border-b border-white/25 pb-1 text-xs text-white/80">
          {highest > 0 ? `eng ko'pi ${highest}` : "hali yo'q"}
        </p>
        <div className="flex h-20 items-end border-b border-white/50">
          {days.map(({ date, value }, index) => (
            <span
              key={date}
              // The band shows which day is chosen even if nobody came.
              className={`flex h-full min-w-0 flex-1 items-end justify-center px-px ${index === selected ? "bg-white/15" : ""}`}
            >
              <span
                className={`w-full max-w-6 rounded-t transition-[height] duration-300 ${index === selected ? "bg-white" : "bg-white/50"}`}
                // Even one person among a thousand is visible.
                style={{ height: value ? `max(3px, ${(value / highest) * 100}%)` : 0 }}
              />
            </span>
          ))}
        </div>
        <div aria-hidden="true" className="flex justify-between pt-1 text-xs text-white/80">
          {days.length <= 7 ? (
            days.map(({ date }, index) => (
              <span
                key={date}
                className={`flex-1 text-center ${index === selected ? "font-semibold text-white" : ""}`}
              >
                {weekday(date)}
              </span>
            ))
          ) : (
            <>
              <span>{shortDate(days[0].date)}</span>
              <span>bugun</span>
            </>
          )}
        </div>
      </div>
    </section>
  );
}
