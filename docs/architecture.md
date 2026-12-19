# Architecture

Status: phase 5. Sections marked *planned* describe the target, not existing code.

## Starting point

Before phase 1 the repository held only a license, a `.gitignore` and a one-line README, so there
was no existing functionality to preserve.

## Components (planned)

```mermaid
flowchart LR
    TG[Telegram] <--> BOT[Bot process<br/>aiogram]
    APP[Mini App<br/>React] -->|REST| API[API process<br/>FastAPI]
    APP <-->|WebSocket| API
    BOT --> SVC[Services]
    API --> SVC
    SVC --> ENG[Game engine<br/>pure Python]
    SVC --> PG[(PostgreSQL)]
    SVC <--> RD[(Redis)]
```

- The **bot** and the **API** are separate processes that share one codebase and the same services.
- Routes and Telegram handlers translate requests; rules and decisions live in services and the
  engine.
- The **engine** imports nothing from FastAPI, aiogram, SQLAlchemy or Redis.
- The server decides everything. Clients send intentions and get a view of the game that contains
  their own cards and only the card counts of others.

### How a game action is processed (planned)

1. Authenticate the player and check that they belong to the game.
2. Take the per-game lock in Redis.
3. Return the earlier result if this action ID was already processed.
4. Load the state, let the engine validate and apply the action, and save the new state.
5. Release the lock and publish an event. Each API worker sends its players their own view.

### Game engine

`UnoGame` holds one game. Each action returns a list of public events, or raises `GameRuleError` with
a code and changes nothing. Three outputs have different audiences:

- `view_for(player)`: what that player may see. Safe to send to them.
- Events: public facts. Safe to send to everyone.
- `to_dict()`: the full secret state, for Redis and `games.snapshot` only.

The API list in the plan has no way to keep a drawn card, so phase 6 also needs a `pass` endpoint. It
also needs one to catch a player who forgot to call UNO.

### Rooms and invitations

- `/uno` reuses the user's open private room, or the group's active room, instead of piling up new ones.
- An invitation is an 8-character code. Its link opens the chat with the bot
  (`t.me/<bot>?start=<code>`), and the bot adds the user to the room. Once a main Mini App is set up in
  @BotFather, links switch to `startapp` by themselves.
- Row locks (and an advisory lock per group) make simultaneous commands take turns, so a room cannot
  overfill and a group cannot get two rooms.
- Data is committed before the bot replies, so a user never gets a link to a room that was not saved.
- The functions that announce the start and the result of a game exist, but nothing calls them until
  games can be played (phase 8).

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
    api/v1/              phase 6
    schemas/             phase 6
    services/          * business logic shared by the bot and the API
    realtime/            phase 8
  scripts/dev_db.py    * local database without Docker
  tests/               * backend tests
  requirements.txt     * runtime dependencies
  requirements-dev.txt * plus test and lint tools
frontend/
  src/App.tsx          * placeholder screen
  src/{pages,features,components,hooks,services,store,types}/   phase 7
docs/architecture.md   * this file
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
    game_rooms ||--o{ room_invitations : has
    game_rooms ||--o{ game_players : seats
    game_rooms ||--o{ games : hosts
    games ||--o{ game_results : produces
    games ||--o{ game_history : logs

    users {
        bigint id PK
        bigint telegram_id UK
        text username
        text first_name
        text last_name
        text photo_url
        timestamptz created_at
        timestamptz updated_at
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
        text mode "private or group"
        bigint telegram_chat_id "group rooms only"
        text status "open, playing, closed"
        smallint max_players "2 to 10"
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
    }
    games {
        uuid id PK
        uuid room_id FK
        text status "active, finished, aborted"
        jsonb snapshot "latest saved state"
        int snapshot_version
        timestamptz started_at
        timestamptz finished_at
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
        bigint user_id FK "null for system events"
        text event_type
        jsonb payload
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
- Redis holds the active state. `games.snapshot` is the recovery copy, and `game_history` is the
  event log.
- `snapshot` and `game_history.payload` contain private cards and must never be returned as is.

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
| 8     | WebSocket and Redis                                |
| 9     | Private and group multiplayer                      |
| 10    | Statistics and leaderboard                         |
| 11    | Security and integration testing                   |
| 12    | Nginx, HTTPS, backups, deployment                  |

## Risks

| Risk | Plan |
| ---- | ---- |
| Long polling allows one running instance per token, so a developer's bot and the production bot would conflict. | Use a separate test bot for development. |
| Telegram opens Mini Apps only over HTTPS. | Use an HTTPS tunnel in development and Nginx with a certificate in production. |
| Launch buttons differ: `web_app` inline buttons work only in private chats. | Use direct links with `startapp` in groups. |
| A direct link can be forwarded outside its group. | Decide in phase 9 whether group rooms check membership. |
| The bot cannot message a user who has never started it. | Treat notifications as optional and show everything in the Mini App too. |
| Simultaneous or repeated requests could corrupt a game. | Per-game lock, action IDs and state versions. |
| Redis data loss would end active games. | Append-only persistence and snapshots in PostgreSQL. |
| With 10 players, the draw pile can run out even after reshuffling the discard pile. | Define and test this case in the engine. |
| Wild cards, +4 challenges and UNO calls leave a turn waiting for input. | Model the waiting state explicitly in the engine. |

## Open product questions

- **Quick play** is on the planned home screen but has no rules or API: match with strangers, or
  start a room at once? Needed by phase 6.
- **Leaving during a game:** does a player who leaves keep their seat and time out every turn, or are
  they removed? The engine supports only the first. Needed by phase 6.
- **Deployment without Docker:** development does not use it. Decide in phase 12 how the server runs
  the services.
- **Redis on Windows:** it has no official Windows build, so phase 8 needs an alternative for
  development.

## Decided

- A game is one round.
- A decision has 30 seconds. Then the player draws one card and loses the turn.
- Local development does not use Docker.
