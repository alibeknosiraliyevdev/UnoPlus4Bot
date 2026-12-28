# Architecture

Status: phase 9. Sections marked *planned* describe the target, not existing code.

## Starting point

Before phase 1 the repository held only a license, a `.gitignore` and a one-line README, so there
was no existing functionality to preserve.

## Components

```mermaid
flowchart LR
    TG[Telegram] <--> BOT[Bot process<br/>aiogram]
    APP[Mini App<br/>React] -->|REST| API[API process<br/>FastAPI]
    APP <-->|WebSocket| API
    BOT --> SVC[Services]
    API --> SVC
    SVC --> ENG[Game engine<br/>pure Python]
    SVC --> PG[(PostgreSQL)]
    PG -->|room changed| API
```

- The **bot** and the **API** share one codebase and the same services. In development they are separate
  processes. In production `RUN_BOT` makes the API process run the bot too, which needs one server only.
- Routes and Telegram handlers translate requests; rules and decisions live in services and the
  engine.
- The **engine** imports nothing from FastAPI, aiogram, or SQLAlchemy.
- The server decides everything. Clients send intentions and get a view of the game that contains
  their own cards and only the card counts of others.

### Game engine

`UnoGame` holds one game. Each action returns a list of public events, or raises `GameRuleError` with
a code and changes nothing. Three outputs have different audiences:

- `view_for(player)`: what that player may see. Safe to send to them.
- Events: public facts. Safe to send to everyone.
- `to_dict()`: the full secret state, for `games.snapshot` only.

### How a game action is processed

1. Check the session token and load the user.
2. Lock the game's room row. Joining, leaving, starting and playing all take this lock first, so
   changes to a room and its game happen one at a time.
3. Check that the user plays in this game. To anyone else the game does not exist.
4. If the 20 seconds are over, apply the timeout.
5. If this player already sent the same `action_id`, return the current state. Otherwise let the engine
   apply the action.
6. Save the state, a history row and, at the end of a game, the results and statistics, in one
   transaction that commits before the response is sent.

### Real-time updates

- The transaction that changes a room or game also sends the room's ID with PostgreSQL's `NOTIFY`, which
  delivers it when the change is committed. Every API process listens and wakes the WebSockets of that
  room, so it does not matter which process, or the bot, made the change.
- `/ws/v1/rooms/{id}` and `/ws/v1/games/{id}` send the whole state as that player may see it, after each
  change and at least every 10 seconds. A client that missed something is right again with the next
  message, so reconnecting needs no special handling.
- The first message from the client is `{"token": ...}`. A token in the address would end up in logs.
  After that the client only listens: actions stay in the REST API, where they have errors and
  `action_id`.
- A refusal closes the connection with 4000 plus the HTTP status, and the error code as the reason.
- `version` in a game grows with each change, so the app can ignore a state that arrives late.

Each API process also runs a clock that looks once a second for turns whose time is up, quick games that
are due and people who stopped waiting for one. Each change locks the room and checks again, so several
clocks do no harm. Someone who misses three turns in a row leaves the room, which loses them the game. If nobody
acts for two whole rounds, the game is stopped without results, because an abandoned game should have no
winner.

### Quick play

- `POST /rooms/quick` seats the player in the oldest quick room that is still waiting, or opens one. The
  game starts 15 seconds after the second player comes, or at once when all 10 seats are taken.
- Someone who is not connected for 25 seconds while waiting loses the seat, so that nobody is matched
  with a player who is gone.

### API

The interactive list is at `/docs` while the API runs. Differences from the plan:

- Added `POST /games/{id}/pass` (keep a drawn card), `POST /games/{id}/catch` (report a forgotten UNO)
  and `GET /rooms/by-code/{code}` (the Mini App receives only a code when it opens).
- `POST /rooms/{id}/join` needs the invitation code, so knowing an ID is not enough to enter.
- `POST /rooms` creates private rooms. Group rooms come from `/uno` in the group.

Sign-in exchanges Telegram's signed `initData`, at most one hour old, for a token valid 12 hours. Every
error has the form `{"error": {"code": ..., "details": ...}}`.

### Mini App

- The app shows what the server sends and never works out the rules itself: playable cards, whose turn it
  is and the time left all come with the game.
- The table takes the color in play. Each color also has its own shape, for people who cannot tell the
  colors apart.
- The lobby and the table are kept up to date by a WebSocket. After a lost connection, or 20 seconds of
  silence, the app connects again, at first without telling the player.
- An action whose answer was lost is sent again with the same `action_id`, so it is applied once.
- Screens follow the player's Telegram theme. Outside Telegram they follow the system's.
- In production the API process also serves the built app, so both have one address. Browsers keep the
  files in `assets/`, whose names change with their content, and ask for the page itself every time.
- When the bot knows the app's address, it puts a button that opens it next to the text field and under
  its messages in private chats.

### Rules

- The bot sends the rules on a user's first Start in a private chat, the plain one or one from an
  invitation link. `users.rules_sent_at` marks that it was done; users who were there before it existed
  count as having had them.
- The rules are written three times: here in `docs/game-rules.md` for developers, in `RULES` of
  `backend/app/bot/texts.py` and on the Rules screen of the Mini App for players. A change to the
  rules changes all three.

### Admin tools

- Every update the bot handles and every signed-in API request adds a row `(user_id, day)` to
  `user_activity`, at most one a day, with the day in Uzbek time (UTC+5). `/stats` counts those rows,
  new users by `created_at` and started games by `started_at`. So does `GET /admin/stats` for the Mini
  App. `active_since` in its answer is the first day with a row, so that earlier days are shown as not
  counted instead of as zero.
- `GET /admin/users` lists people, 50 at a time, by two marks. `users.started_bot` is set by any private message to the bot, which takes
  pressing Start, and `users.opened_app` by signing in to the Mini App. `started_bot` is NULL for
  people who came before the rules were sent on the first Start, until they write again. Nothing
  resets the marks, so someone who blocked the bot later still counts as having started it.
- The routes under `/admin` answer 403 to everyone but the Telegram user in `ADMIN_ID`. `is_admin` in
  the answer to signing in only decides whether the Mini App shows the screen.
- The Mini App can open a chat only by username (`openTelegramLink`). For someone without one it asks
  `POST /admin/users/{id}/link`, and the bot sends the admin a message that mentions the person.
- `/broadcast` copies the admin's message with `copyMessage` in the handler itself, one user at a time
  with a short pause. aiogram handles updates as tasks, so the bot keeps answering meanwhile. When
  Telegram asks to slow down, it waits as long as asked. A restart in the middle stops the rest.
- The API process that runs the bot (`RUN_BOT`) also sends the morning report when `ADMIN_ID` is set.
  Once a minute it checks whether it is past 09:00 in Uzbekistan and today's row in `daily_reports`
  is missing. It adds the row and sends in one transaction, so a failed send is tried again a minute
  later and two processes never both send. An admin who blocked the bot is not asked again that day.

### Backups

- With `ADMIN_ID` and `BACKUP_PASSWORD` set, the process that runs the bot also sends the admin a backup
  every morning, in the same way as the report. `daily_backups` has a row for each day it went out.
- `pg_dump` must not be older than the server, whose version Railway decides. So `services/backup.py`
  copies the rows with `COPY` in one read-only transaction, which shows all tables at one moment and
  does not hold up the game. The tables themselves come from the migrations: the file names the one it
  was made at, and restoring goes to that one, loads the rows and then applies the later ones.
- The file is a ZIP archive encrypted with AES-256-GCM. The key comes from the password through scrypt.
  A wrong password and a damaged file are both noticed before anything is written.
- Telegram takes at most 50 MB from a bot. If the file gets larger, the admin is told instead.

### Complaints

- A complaint from the bot or from `POST /complaints` is saved first and then sent to the Telegram user in
  `ADMIN_ID`. If Telegram does not deliver it, the admin still finds it with `/complaints`.
- A player can send five an hour, with up to 1000 characters each.

### Rooms and invitations

- `/uno` reuses the user's open private room, or the group's active room, instead of piling up new ones.
- An invitation is an 8-character code. Its link opens the chat with the bot
  (`t.me/<bot>?start=<code>`), and the bot adds the user to the room. Once a main Mini App is set up in
  @BotFather, links switch to `startapp` by themselves.
- Row locks (and an advisory lock per group) make simultaneous commands take turns, so a room cannot
  overfill and a group cannot get two rooms.
- Data is committed before the bot replies, so a user never gets a link to a room that was not saved.
- A group's room is only for members of the group. Telegram is asked once, when someone takes a seat,
  and without a clear answer the seat is refused. Telegram promises an answer about other people only to
  bots that are admins of the group.
- In a private room the owner starts the game. In a group any seated player can, because the person who
  opened the room may be away.
- The owner of a private or group room can remove a player while no game is on. The player cannot
  join that room again. Nobody is removed during a game, where leaving would count as a loss, or from
  quick play, which has no real owner.
- Friends and groups can play again: after a game the room stays open. Whoever goes to the home screen
  leaves it. It closes when fewer than two players remain, or 10 minutes after the last change. A player
  who is still reading the results is taken into the next game.
- A quick room closes when its game ends. The results of every game stay for the statistics.
- A room whose game has not started closes after 12 hours in which nothing happens. Otherwise the next
  day's game would begin with people who sat down the day before.
- When a group becomes a supergroup, Telegram changes its ID, and its rooms move along.

### Messages about games

- The transaction that starts or ends a game leaves a row in `game_notices`. An API process deletes the
  row and then sends the messages, so nobody gets a message twice; if the process dies in between, that
  message is lost.
- Group games are announced in the group. In private rooms each player gets a message, except the one who
  started the game. Quick games are not announced.
- Whoever joins is announced to the group, or to the owner of a private room.

### Chat

- `POST /games/{id}/messages` takes words or an emoji, up to 200 characters. A player can send five in ten
  seconds.
- The messages come with the state of the game, the newest 30 of them, so they need no second connection.
  A message does not change the game's `version`, because it is not a move.
- They are deleted when the game ends.
- While waiting in a room, before a game or between games, players write to each other with
  `POST /rooms/{id}/messages`, with the same limits. These messages come with the state of the room and
  are deleted when the room closes. A game has its own chat. A message counts as a change of the room,
  so a room where people talk does not close for being idle.

### Voice chat

- Players of private and group rooms can talk before, during and after games. Quick rooms, where
  strangers meet, have no voice chat. Without the `LIVEKIT_*` settings nobody sees it.
- The voices go through LiveKit, because phones connected directly to each other would need a relay
  server anyway and could not serve ten people. Our server only decides who gets in:
  `POST /rooms/{id}/voice` gives someone seated in the room a token for that room, valid for 2 minutes,
  with which they may listen and use their microphone and nothing else.
- Leaving, being removed by the owner and being voted out also disconnect the player at LiveKit and
  revoke the token. After missed turns only the app disconnects: that player was away anyway.
- The app connects only when the player touches "Ovoz", since LiveKit counts the minutes of everyone
  connected. It loads the LiveKit library then too. The others learn of it from a chat message.
- The connection belongs to the room, not to a screen, so it lasts from the lobby through all games.
  It ends as soon as the player is on another screen.
- Trouble with LiveKit or the microphone shows a message and never stops the game.

## Directory structure

`*` marks what exists now. Other folders are created in the phase that fills them.

```text
backend/
  app/
    main.py            * FastAPI application, GET /health
    config.py          * settings
    bot/
      main.py          * bot process
      handlers/        * one module per feature
      keyboards/       * inline buttons
      services/        * invitation links, notifications
      middleware.py    * registers the sender
      texts.py         * everything the bot says
    models/            * database tables
    migrations/        * Alembic
    database.py        * sessions
    repositories/      * queries
    game_engine/       * rules of UNO, see game-rules.md
    api/v1/            * routes
    api/mini_app.py    * serves the built Mini App
    schemas/           * request and response bodies
    services/          * business logic shared by the bot and the API
    realtime/          * WebSockets, the clock and messages about games
  scripts/dev_db.py    * local database without Docker
  scripts/dev_login.py * sign-in links for a normal browser
  scripts/restore_backup.py * puts a backup into an empty database
  tests/               * backend tests
  requirements.txt     * runtime dependencies
  requirements-dev.txt * plus test and lint tools
frontend/
  src/pages/           * one component per screen
  src/features/game/   * parts of the game table
  src/features/voice/  * voice chat controls
  src/components/      * cards, buttons, dialogs
  src/store/           * state and everything that changes it
  src/services/        * API client, Telegram, texts
  src/hooks/  src/types/  src/test/
docs/architecture.md   * this file
railpack.json          * how Railway builds and starts the service
requirements.txt       * lets Railway recognize a Python project
.railway/railway.ts    * the project on Railway
```

## Database

Models are in `backend/app/models`, migrations in `backend/app/migrations`.

```mermaid
erDiagram
    users ||--|| user_statistics : has
    users ||--o{ game_rooms : owns
    users ||--o{ game_players : "sits in"
    users ||--o{ game_results : gets
    users ||--o{ user_achievements : earns
    users ||--o{ complaints : writes
    game_rooms ||--o{ room_invitations : has
    game_rooms ||--o{ game_players : seats
    game_rooms ||--o{ games : hosts
    games ||--o{ game_results : produces
    games ||--o{ game_history : logs
    games ||--o{ game_notices : "waits to announce"
    games ||--o{ game_messages : "chat until it ends"
    users ||--o{ game_messages : writes
    game_rooms ||--o{ room_messages : "chat while waiting"
    users ||--o{ room_messages : writes
    games ||--o{ removal_votes : "votes to send away"
    users ||--o{ user_activity : "is active on"

    users {
        bigint id PK
        bigint telegram_id UK
        text username
        text first_name
        text last_name
        text photo_url
        timestamptz rules_sent_at "on the first Start"
        bool started_bot "NULL if not known"
        bool opened_app
        timestamptz created_at
        timestamptz updated_at
    }
    daily_reports {
        date day PK "in Uzbek time"
        timestamptz sent_at
    }
    daily_backups {
        date day PK "in Uzbek time"
        timestamptz sent_at
    }
    user_activity {
        bigint user_id PK, FK
        date day PK "in Uzbek time"
    }
    user_statistics {
        bigint user_id PK, FK
        int games_played
        int wins
        int total_score
        timestamptz created_at
        timestamptz updated_at
    }
    game_rooms {
        uuid id PK
        bigint owner_id FK
        text mode "private, group or quick"
        bigint telegram_chat_id "group rooms only"
        text status "open, playing, closed"
        smallint max_players "2 to 10"
        timestamptz starts_at "quick rooms only"
        timestamptz created_at
        timestamptz updated_at
    }
    room_invitations {
        uuid id PK
        uuid room_id FK
        text code UK
        timestamptz expires_at
        timestamptz created_at
    }
    game_players {
        uuid room_id PK, FK
        bigint user_id PK, FK
        smallint seat "0 to 9"
        timestamptz joined_at
        timestamptz left_at
        timestamptz removed_at "by the owner"
        timestamptz last_seen_at
    }
    games {
        uuid id PK
        uuid room_id FK
        text status "active, finished, aborted"
        jsonb snapshot "latest saved state"
        int snapshot_version
        timestamptz started_at
        timestamptz finished_at
        timestamptz decision_deadline "null when over"
    }
    game_results {
        uuid game_id PK, FK
        bigint user_id PK, FK
        smallint placement "1 is the winner"
        int score
    }
    game_history {
        bigint id PK
        uuid game_id FK "unique with sequence"
        int sequence
        bigint user_id FK "null for timeouts"
        uuid action_id "unique with game and user"
        text event_type
        jsonb payload
        timestamptz created_at
    }
    game_notices {
        bigint id PK
        uuid game_id FK
    }
    game_messages {
        bigint id PK
        uuid game_id FK
        bigint user_id FK
        text text
        timestamptz created_at
    }
    room_messages {
        bigint id PK
        uuid room_id FK
        bigint user_id FK
        text text
        timestamptz created_at
    }
    complaints {
        bigint id PK
        bigint user_id FK
        text text
        timestamptz created_at
    }
    user_achievements {
        bigint user_id PK, FK
        text code PK
        timestamptz earned_at
    }
```

- Losses and win rate are calculated from `games_played` and `wins`, not stored.
- `user_statistics` repeats what `game_results` implies, to keep the leaderboard fast. Both are
  written in one transaction.
- `games.snapshot` is the state of the game, and `game_history` is the log of what changed it.
- `snapshot` contains private cards and must never be returned as is.

Rules the database enforces itself, so that a bug or a race cannot break them:

- A room allows 2 to 10 players, and only group rooms have a Telegram chat.
- A seat belongs to one player at a time and becomes free when that player leaves.
- A room has at most one active game, and a game at most one winner.
- `finished_at` is set exactly when a game is no longer active.

Statuses are text with a CHECK constraint instead of PostgreSQL enums, which are harder to change.

## Roadmap

| Phase | Result                                             |
| ----- | -------------------------------------------------- |
| 1     | Architecture and project setup                     |
| 2     | Database models and migrations                     |
| 3     | Game engine                                        |
| 4     | Full engine test suite, at least 90% coverage      |
| 5     | Telegram bot                                       |
| 6     | Authentication and REST API                        |
| 7     | Mini App frontend                                  |
| 8     | WebSocket updates and quick play                   |
| 9     | Private and group multiplayer                      |
| 10    | Statistics and leaderboard                         |
| 11    | Security and integration testing                   |
| 12    | Deployment on Railway, backups, monitoring         |

## Risks

| Risk | Plan |
| ---- | ---- |
| Long polling allows one running instance per token, so a developer's bot and the production bot would conflict. | Use a separate test bot for development, and one replica in production. |
| Telegram opens Mini Apps only over HTTPS. | Develop in a normal browser with `scripts.dev_login`. Railway provides HTTPS in production. |
| Launch buttons differ: `web_app` inline buttons work only in private chats. | Use direct links with `startapp` in groups. |
| A direct link can be forwarded outside its group. | The bot checks membership before giving a seat. |
| The bot cannot message a user who has never started it. | Treat notifications as optional and show everything in the Mini App too. |
| Simultaneous or repeated requests could corrupt a game. | Per-game lock, action IDs and state versions. |
| A restart could end active games. | All state is in PostgreSQL, and the app connects again by itself. |
| With 10 players, the draw pile can run out even after reshuffling the discard pile. | Define and test this case in the engine. |
| Wild cards, draw cards and UNO calls leave a turn waiting for input. | Model the waiting state explicitly in the engine. |

## Decided

- A game is one round.
- Only members of a Telegram group can join its room.
- A game goes on until only one player has cards. The first to run out of cards wins.
- A player who leaves is removed from the game. If nobody has won yet, the last one remaining wins.
- A decision has 20 seconds. Then the player draws one card and loses the turn.
- A player who misses three turns in a row is out, as if they had left.
- The others can vote out a player who has missed a turn and is missing another; more than half of
  them must agree. A vote counts until that player does something.
- PostgreSQL replaces Redis for locks and messages between processes. Redis can be added if there are
  ever more players than that can serve.
- Local development does not use Docker.
- Production runs on Railway instead of a VPS with Docker Compose and Nginx. Its configuration is
  `.railway/railway.ts`, because Railway stops reading `railway.json` on 2027-01-01.
