import { useEffect } from "react";

import { Failure, Loading, Notices } from "./components/Status";
import { Complaint } from "./pages/Complaint";
import { GameTable } from "./pages/GameTable";
import { Home } from "./pages/Home";
import { Leaderboard } from "./pages/Leaderboard";
import { Lobby } from "./pages/Lobby";
import { Profile } from "./pages/Profile";
import { Rules } from "./pages/Rules";
import { Stats } from "./pages/Stats";
import { Users } from "./pages/Users";
import { useApp } from "./store/app";

const SCREENS = {
  home: Home,
  lobby: Lobby,
  game: GameTable,
  profile: Profile,
  leaderboard: Leaderboard,
  rules: Rules,
  complaint: Complaint,
  users: Users,
  stats: Stats,
};

export default function App() {
  const { status, failure, screen, start } = useApp();
  useEffect(() => void start(), [start]);

  if (status !== "ready") {
    return (
      <main className="flex min-h-dvh">
        {status === "loading" && <Loading />}
        {status === "failed" && <Failure message={failure} onRetry={start} />}
        {status === "outside-telegram" && (
          <p className="m-auto max-w-xs p-4 text-center">
            Bu o'yin Telegram ichida ochiladi. Botga /uno yuboring va havolani bosing.
          </p>
        )}
      </main>
    );
  }
  const CurrentScreen = SCREENS[screen.name];
  return (
    <>
      {/* A new game starts with a fresh table. */}
      <CurrentScreen key={screen.name === "game" ? screen.gameId : screen.name} />
      <Notices />
    </>
  );
}
