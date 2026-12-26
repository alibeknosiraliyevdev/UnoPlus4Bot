import { useCallback, useEffect, useState, type CSSProperties } from "react";

import { Button } from "../components/Button";
import { Card, CardBack, COLOR_VALUES, Shape } from "../components/Card";
import { Loading } from "../components/Status";
import { Bubble } from "../features/game/Bubble";
import { ChatDialog } from "../features/game/ChatDialog";
import { ColorDialog } from "../features/game/ColorDialog";
import { Hand } from "../features/game/Hand";
import { Opponents } from "../features/game/Opponents";
import { ResultsDialog } from "../features/game/ResultsDialog";
import { VoiceControls } from "../features/voice/VoiceControls";
import { useBubbles } from "../hooks/useBubbles";
import { useSecondsLeft } from "../hooks/useSecondsLeft";
import { useUnoShouts } from "../hooks/useUnoShouts";
import { openRoom, quickPlay } from "../services/api";
import { shoutUno } from "../services/sound";
import { confirmAction, showBackButton, vibrate } from "../services/telegram";
import { COLOR_NAMES } from "../services/texts";
import { useApp } from "../store/app";
import type { Game, Room } from "../types/api";

function turnText(game: Game, isMyTurn: boolean, myPlace: number | null): string {
  if (game.phase === "finished") return "O'yin tugadi";
  if (!isMyTurn) {
    const current = game.players.find((player) => player.id === game.current_player_id);
    const turn = `Navbat: ${current?.name}`;
    return myPlace === null ? turn : `Siz ${myPlace}-o'rindasiz! ${turn}`;
  }
  if (game.phase === "after_draw") return "Olgan kartangiz mos keldi";
  if (game.phase === "choose_color") return "Rangni tanlang";
  if (game.pending_draw > 0) {
    const answer = game.top_card.value === "wild_draw_four" ? "+4" : "+2 yoki +4";
    return game.playable_card_ids.length > 0
      ? `${answer} tashlang yoki ${game.pending_draw} ta karta oling`
      : `${game.pending_draw} ta karta olasiz`;
  }
  return game.playable_card_ids.length > 0 ? "Navbat sizda" : "Mos karta yo'q, karta oling";
}

/** Whether the room stays open after the game. */
const canReplay = (room: Room | null) =>
  room !== null && room.mode !== "quick" && room.status !== "closed";

export function GameTable() {
  const {
    screen, game, room, me, busy, deadline, watchGame, watchReplay, act, sendMessage, go, enterRoom,
    voteToRemove,
  } = useApp();
  const gameId = screen.name === "game" ? screen.gameId : null;
  useEffect(() => (gameId ? watchGame(gameId) : undefined), [gameId, watchGame]);
  const seconds = useSecondsLeft(deadline);
  const [wildCard, setWildCard] = useState<number | null>(null);
  /** The decision in which I called UNO in advance. */
  const [calledUno, setCalledUno] = useState<number | null>(null);

  const bubbles = useBubbles(game?.messages);
  useUnoShouts(game?.last_uno_call, me?.id);
  const [isChatOpen, setChatOpen] = useState(false);
  /** The newest message when the chat was last open. */
  const [lastRead, setLastRead] = useState(0);

  const leave = useCallback(async () => {
    const { game, go, leaveRoom } = useApp.getState();
    if (!game || game.results) {
      // Players who go home give up their seat. With nobody to play with, the room closes.
      if (game && canReplay(useApp.getState().room)) await leaveRoom();
      go({ name: "home" });
    } else {
      const { me } = useApp.getState();
      const place = game.players.find((player) => player.id === me?.id)?.place ?? null;
      const cost =
        place === null ? "Bu mag'lubiyat hisoblanadi." : `${place}-o'rin sizda qoladi.`;
      if (await confirmAction(`O'yindan chiqasizmi? ${cost}`)) await leaveRoom();
    }
  }, []);
  useEffect(() => showBackButton(leave), [leave]);

  const replayRoomId = game?.results && room && room.mode !== "quick" ? game.room_id : null;
  useEffect(
    () => (replayRoomId ? watchReplay(replayRoomId) : undefined),
    [replayRoomId, watchReplay],
  );

  const decision = game?.decision;
  useEffect(() => setWildCard(null), [decision]);

  if (!game || !me) return <Loading />;

  const myPlace = game.players.find((player) => player.id === me.id)?.place ?? null;
  const isMyTurn = game.current_player_id === me.id && game.phase !== "finished";
  const canPlayCard = isMyTurn && (game.phase === "play" || game.phase === "after_draw");
  const canCallUno =
    game.uno_pending_player_id === me.id ||
    (canPlayCard && game.hand.length === 2 && calledUno !== game.decision);
  const forgetful = game.players.find(
    (player) =>
      player.id === game.uno_pending_player_id && player.id !== me.id && myPlace === null,
  );

  const vote = game.removal_vote;
  const absent = vote && game.players.find((player) => player.id === vote.user_id);

  const myBubble = bubbles[me.id];
  const unread = game.messages.filter((m) => m.user_id !== me.id && m.id > lastRead).length;

  function closeChat() {
    setLastRead(game?.messages.at(-1)?.id ?? 0);
    setChatOpen(false);
  }

  function playCard(cardId: number) {
    vibrate("tap");
    const isWild = game?.hand.find((card) => card.id === cardId)?.color === null;
    // The color does not matter if this card ends the game.
    const playing = game?.players.filter((player) => player.place === null).length;
    const endsGame = game?.hand.length === 1 && playing === 2;
    if (isWild && !endsGame) setWildCard(cardId);
    else void act({ type: "play", card_id: cardId });
  }

  async function callUno(current: number) {
    shoutUno();
    if (await act({ type: "uno" })) setCalledUno(current);
  }

  const surface = {
    "--table-color": game.color ? `var(--color-table-${game.color})` : "var(--color-ink)",
  } as CSSProperties;

  return (
    <main
      className="table-surface flex h-dvh flex-col overflow-hidden pb-[env(safe-area-inset-bottom)]"
      style={surface}
    >
      <div className="flex items-center justify-between px-4 pt-2">
        <p aria-label={game.direction === 1 ? "Yo'nalish: o'ngga" : "Yo'nalish: chapga"}>
          <span className="max-[25rem]:hidden">Yo'nalish </span>
          <span aria-hidden="true">{game.direction === 1 ? "⟶" : "⟵"}</span>
        </p>
        <div className="-mr-2 flex">
          {room && <VoiceControls room={room} players={game.players} myId={me.id} onTable />}
          <button
            type="button"
            onClick={() => setChatOpen(true)}
            aria-label={unread ? `Chat, ${unread} ta yangi xabar` : "Chat"}
            className="flex min-h-11 items-center gap-1.5 px-2 font-semibold"
          >
            Chat
            {unread > 0 && (
              <span className="grid h-5 min-w-5 place-items-center rounded-full bg-white px-1 text-xs text-ink">
                {unread}
              </span>
            )}
          </button>
          <button type="button" onClick={leave} className="min-h-11 px-2 font-semibold">
            Chiqish
          </button>
        </div>
      </div>
      <Opponents game={game} myId={me.id} bubbles={bubbles} />

      {/* The cards shrink to the height that is left between the players and the controls. */}
      <div className="@container-size flex min-h-0 grow flex-col items-center justify-center gap-3">
        <div className="flex items-center gap-6 [--card-width:min(7.5rem,calc((100cqh-4.5rem)/1.4))]">
          <button
            type="button"
            disabled={busy || !isMyTurn || game.phase !== "play"}
            onClick={() => act({ type: "draw" })}
            aria-label={`Karta olish, ${game.draw_pile_count} ta qoldi`}
            className="rounded-xl shadow-[5px_5px_0_rgb(0_0_0/0.25)] transition-transform enabled:active:translate-y-1"
          >
            <CardBack />
          </button>
          <div
            key={game.top_card.id}
            className="card-landing"
            style={{ "--from-y": "-8rem" } as CSSProperties}
          >
            <Card card={game.top_card} />
          </div>
        </div>
        {game.color && (
          <p className="flex shrink-0 items-center gap-2 rounded-full bg-black/25 px-4 py-1.5">
            <Shape color={game.color} className="w-4" style={{ color: COLOR_VALUES[game.color] }} />
            {COLOR_NAMES[game.color]} rang
            {game.pending_draw > 0 && <strong className="ml-1 font-display">+{game.pending_draw}</strong>}
          </p>
        )}
      </div>

      <div className="relative flex min-h-28 shrink-0 flex-col items-center justify-end gap-3 px-4">
        {myBubble && <Bubble key={myBubble.id} message={myBubble} className="bottom-full" />}
        <div className="flex items-center gap-3 text-center text-lg font-semibold">
          <p role="status">{turnText(game, isMyTurn, myPlace)}</p>
          {seconds !== null && (
            <span
              role="timer"
              aria-label={`${seconds} soniya qoldi`}
              className={`grid size-10 place-items-center rounded-full font-display text-base ${seconds <= 10 ? "bg-white text-red" : "bg-black/25"}`}
            >
              {seconds}
            </span>
          )}
        </div>
        {vote?.user_id === me.id && (
          <p role="alert" className="text-center font-semibold">
            Siz navbatni o'tkazib yubordingiz. Yuring, aks holda ovoz bilan chiqarilasiz ({vote.votes}/
            {vote.needed}).
          </p>
        )}
        <div className="flex flex-wrap justify-center gap-2 empty:hidden">
          {/* The same as touching the pile. Without it a playable card looks compulsory. */}
          {isMyTurn && game.phase === "play" && (
            <Button kind="light" disabled={busy} onClick={() => act({ type: "draw" })}>
              {game.pending_draw > 0 ? `${game.pending_draw} ta karta olish` : "Karta olish"}
            </Button>
          )}
          {isMyTurn && game.phase === "after_draw" && (
            <Button kind="light" disabled={busy} onClick={() => act({ type: "pass" })}>
              Kartani qoldirish
            </Button>
          )}
          {canCallUno && (
            <Button className="font-display ring-2 ring-white" disabled={busy} onClick={() => callUno(game.decision)}>
              UNO!
            </Button>
          )}
          {vote && absent && vote.user_id !== me.id && (
            <Button kind="light" disabled={busy || vote.voted} onClick={() => voteToRemove(vote.user_id)}>
              {vote.voted ? "Ovoz berdingiz" : (
                <>
                  <span className="inline-block max-w-32 truncate align-bottom">{absent.name}</span> o'ynamayapti.
                  Chiqarish
                </>
              )}{" "}
              {vote.votes}/{vote.needed}
            </Button>
          )}
          {forgetful && (
            <Button kind="light" disabled={busy} onClick={() => act({ type: "catch" })}>
              <span className="inline-block max-w-32 truncate align-bottom">{forgetful.name}</span> UNO
              demadi. Tutish!
            </Button>
          )}
        </div>
      </div>

      <Hand game={game} disabled={busy} onPlay={playCard} />

      {wildCard !== null && (
        <ColorDialog
          onClose={() => setWildCard(null)}
          onChoose={(color) => {
            setWildCard(null);
            void act({ type: "play", card_id: wildCard, color });
          }}
        />
      )}
      {isMyTurn && game.phase === "choose_color" && !busy && (
        <ColorDialog onChoose={(color) => act({ type: "choose-color", color })} />
      )}
      {isChatOpen && !game.results && (
        <ChatDialog
          messages={game.messages}
          myId={me.id}
          notice={isMyTurn && seconds !== null ? `Navbat sizda, ${seconds} soniya qoldi` : null}
          backLabel="O'yinga qaytish"
          onSend={sendMessage}
          onClose={closeChat}
        />
      )}
      {game.results && (
        <ResultsDialog
          game={game}
          myId={me.id}
          busy={busy}
          onHome={leave}
          onPlayAgain={() =>
            canReplay(room)
              ? go({ name: "lobby", roomId: game.room_id })
              : void enterRoom(room?.mode === "quick" ? quickPlay : openRoom)
          }
          mode={room?.mode}
          isClosed={room?.status === "closed"}
          voice={room && <VoiceControls room={room} players={game.players} myId={me.id} />}
        />
      )}
    </main>
  );
}
