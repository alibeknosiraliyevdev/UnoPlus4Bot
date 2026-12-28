import { useCallback, useState } from "react";

import { Avatar } from "../components/Avatar";
import { Button } from "../components/Button";
import { Page } from "../components/Page";
import { Failure, Loading } from "../components/Status";
import { useLoaded } from "../hooks/useLoaded";
import { getPeople } from "../services/api";
import { errorText } from "../services/texts";
import { useApp } from "../store/app";
import type { AudienceGroup, People, Person } from "../types/api";

const GROUPS: [AudienceGroup, string][] = [
  ["started", "Start bosgan"],
  ["only_app", "Faqat ilovada"],
  ["others", "Boshqalar"],
];

function PeopleList({ group, first }: { group: AudienceGroup; first: People }) {
  const { openPerson, showMessage } = useApp();
  const [more, setMore] = useState<Person[]>([]);
  const [loading, setLoading] = useState(false);
  const people = [...first.users, ...more];

  async function showMore() {
    setLoading(true);
    try {
      const { users } = await getPeople(group, people.at(-1)?.id);
      setMore([...more, ...users]);
    } catch (error) {
      showMessage(errorText(error));
    } finally {
      setLoading(false);
    }
  }

  if (people.length === 0) return <p className="text-muted">Bu yerda hali hech kim yo'q.</p>;
  return (
    <>
      <ul className="divide-y divide-panel">
        {people.map((person) => (
          <li key={person.id}>
            <button
              type="button"
              onClick={() => void openPerson(person)}
              className="flex w-full items-center gap-3 py-2 text-left"
            >
              <Avatar user={person} className="size-12 text-lg" />
              <span className="min-w-0 grow">
                <span className="block truncate font-semibold">{person.name}</span>
                <span className="block truncate text-sm text-muted">
                  {person.username ? `@${person.username}` : `ID ${person.telegram_id}`}
                </span>
              </span>
            </button>
          </li>
        ))}
      </ul>
      {people.length < first.counts[group] && (
        <Button kind="plain" disabled={loading} onClick={() => void showMore()}>
          Yana ko'rsatish
        </Button>
      )}
    </>
  );
}

/** For the admin: who uses the bot. Tapping someone opens the chat with them. */
export function Users() {
  const go = useApp((state) => state.go);
  const [group, setGroup] = useState<AudienceGroup>("started");
  const [counts, setCounts] = useState<People["counts"] | null>(null);
  const load = useCallback(async () => {
    const people = await getPeople(group);
    setCounts(people.counts);
    return people;
  }, [group]);
  const loaded = useLoaded(load);
  const back = useCallback(() => go({ name: "home" }), [go]);

  return (
    <Page title="Foydalanuvchilar" onBack={back}>
      <div className="grid grid-cols-3 gap-1 rounded-xl bg-panel p-1">
        {GROUPS.map(([name, label]) => (
          <button
            key={name}
            type="button"
            aria-pressed={name === group}
            onClick={() => setGroup(name)}
            className={`min-h-14 rounded-lg px-1 text-sm ${name === group ? "bg-page font-semibold" : "text-muted"}`}
          >
            <span className="block font-display text-lg">{counts?.[name] ?? "–"}</span> {label}
          </button>
        ))}
      </div>
      {group === "others" && (
        <p className="text-sm text-muted">
          Faqat guruhda yozganlar yoki Start bosgani noma'lum eski foydalanuvchilar. Botga yana
          yozishsa, o'z ro'yxatiga o'tadi.
        </p>
      )}
      {loaded.status === "loading" && <Loading />}
      {loaded.status === "failed" && <Failure message={loaded.message} onRetry={loaded.retry} />}
      {loaded.status === "ready" && <PeopleList key={group} group={group} first={loaded.data} />}
    </Page>
  );
}
