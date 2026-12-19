# UnoPlus4Bot

A platform for playing UNO with friends in Telegram: a bot, a Mini App and a game server.

**Status:** phase 3 of 12. The database schema and the game engine are ready, but players cannot reach
them yet: the bot answers `/start` and `/help`, the API has a health check, and the Mini App shows a
placeholder.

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
| `LOG_LEVEL`         |                | `INFO`  | `DEBUG`, `INFO`, `WARNING`, `ERROR` or `CRITICAL` |
| `POSTGRES_PASSWORD` | database       |         | Any password, chosen before the first start       |
| `POSTGRES_PORT`     |                | `5433`  | Port of the local database                        |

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
cd backend; uvicorn app.main:app --reload       # API: http://127.0.0.1:8000/docs
cd frontend; npm run dev                        # Mini App: http://localhost:5173
```

Run only one bot process per token. Use a separate test bot for development.

## Checks

The tests need no token or network. Those in `tests/database` need the local database to be running;
they create a temporary database and drop it afterwards. To skip them, add
`--ignore tests/database`.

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
