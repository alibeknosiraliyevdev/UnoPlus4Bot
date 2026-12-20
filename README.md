# UnoPlus4Bot

A platform for playing UNO with friends in Telegram: a bot, a Mini App and a game server.

**Status:** phase 9 of 12. Friends or strangers can play complete games in the Mini App and see each
move at once. It is not online yet, so for now it opens only in a browser on the developer's computer.

| Part       | Technology                            |
| ---------- | ------------------------------------- |
| `backend`  | Python, FastAPI, aiogram              |
| `frontend` | React, TypeScript, Vite, Tailwind CSS |
| Database   | PostgreSQL, SQLAlchemy 2, Alembic     |

See [docs/architecture.md](docs/architecture.md) for the design, roadmap and risks, and
[docs/game-rules.md](docs/game-rules.md) for the exact rules.

## Setup

You need Python 3.12 or newer, a current Node.js release, PostgreSQL 16 or newer and a bot token
from [@BotFather](https://t.me/BotFather). Docker is not needed. Commands are for PowerShell,
from the repository root:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r backend/requirements-dev.txt
npm --prefix frontend install
Copy-Item .env.example .env   # skip if you already have .env
```

Then fill in `.env`:

| Variable            | Required for   | Default | Meaning                                           |
| ------------------- | -------------- | ------- | ------------------------------------------------- |
| `BOT_TOKEN`         | bot            |         | Token from @BotFather                             |
| `ADMIN_ID`          |                |         | Telegram ID of the admin, who receives complaints |
| `LOG_LEVEL`         |                | `INFO`  | `DEBUG`, `INFO`, `WARNING`, `ERROR` or `CRITICAL` |
| `JWT_SECRET`        | API            |         | At least 32 random characters that sign sessions  |
| `POSTGRES_PASSWORD` | database       |         | Any password, chosen before the first start       |
| `POSTGRES_PORT`     |                | `5433`  | Port of the local database                        |

## Bot commands

| Command        | Private chat                              | Group                             |
| -------------- | ----------------------------------------- | --------------------------------- |
| `/uno`         | Opens your room and gives an invitation   | Opens one shared room for the group |
| `/profile`     | Your results                              | Same                              |
| `/leaderboard` | Top 10 players                            | Same                              |
| `/complaint`   | Sends a complaint to the admin            | Asks to write in private          |
| `/help`        | Commands and how to play                  | Same                              |
| `/complaints`  | Admin only: the latest complaints         |                                   |

The "Shikoyatlar" button in the chat and in the Mini App does the same as `/complaint`. The bot can
write to the admin only after the admin has pressed Start in it.

In a group, only its members can join the room and any of them can start the game. The bot announces in
the group who joins, when a game starts and who wins. Telegram may hide the member list from the bot; if
members are refused, make the bot an admin of the group.

## Database

```powershell
cd backend
python -m scripts.dev_db start      # also: stop, status
alembic upgrade head                # create or update the tables
```

The script runs a separate server for this project, with its data in `.postgres/`. It does not touch
a PostgreSQL service already running on the computer. Start it again after a reboot.

After changing a model, create a migration and read it before applying it:

```powershell
alembic revision --autogenerate -m "describe the change"
```

## Run

Use a separate terminal for each:

```powershell
cd backend; python -m app.bot.main              # bot: goes online with the token in .env
cd backend; uvicorn app.main:app --reload --port 8010   # API: http://127.0.0.1:8010/docs
cd frontend; npm run dev                        # Mini App: http://localhost:5173
```

To play on your own computer, start the database, the API and the Mini App, then print one sign-in link
per test player and open each in a separate private window:

```powershell
cd backend; python -m scripts.dev_login 1 2
```

Run only one bot process per token. Use a separate test bot for development.

## Checks

The tests need no token or network. Many need the local database to be running; they create a
temporary database and drop it afterwards. To skip those, run `pytest -m "not database"`.

```powershell
cd backend
pytest --cov
ruff check .
ruff format --check .
mypy
```

```powershell
cd frontend
npm test
npm run build
```

## License

[MIT](LICENSE)
