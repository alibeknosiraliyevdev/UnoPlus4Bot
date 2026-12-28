# UnoPlus4Bot

A platform for playing UNO with friends in Telegram: a bot, a Mini App and a game server.

**Status:** phase 9 of 12, and ready to be put online on Railway. Friends or strangers can play complete
games in the Mini App and see each move at once. Security testing and limits on the number of requests
(phase 11) are still to come.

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
| `ADMIN_ID`          |                |         | Telegram ID of the admin: complaints, stats, broadcasts |
| `LOG_LEVEL`         |                | `INFO`  | `DEBUG`, `INFO`, `WARNING`, `ERROR` or `CRITICAL` |
| `BACKUP_PASSWORD`   | backups        |         | At least 12 characters. Encrypts the daily backup, see "Backups" |
| `JWT_SECRET`        | API            |         | At least 32 random characters that sign sessions  |
| `LIVEKIT_URL`, `LIVEKIT_API_KEY`, `LIVEKIT_API_SECRET` | voice chat | | A LiveKit project. Without all three, voice chat is hidden |
| `POSTGRES_PASSWORD` | database       |         | Any password, chosen before the first start       |
| `POSTGRES_PORT`     |                | `5433`  | Port of the local database                        |

## Bot commands

| Command        | Private chat                              | Group                             |
| -------------- | ----------------------------------------- | --------------------------------- |
| `/uno`         | Opens your room and gives an invitation   | Opens one shared room for the group |
| `/profile`     | Your results                              | Same                              |
| `/leaderboard` | Top 10 players                            | Same                              |
| `/rules`       | The rules of the game                     | Same                              |
| `/complaint`   | Sends a complaint to the admin            | Asks to write in private          |
| `/help`        | Commands and how to play                  | Same                              |
| `/complaints`  | Admin only: the latest complaints         |                                   |
| `/stats`       | Admin only: active people day by day      |                                   |
| `/users`       | Admin only: how many started the bot, and a button to the list | |
| `/broadcast`   | Admin only: a message to everyone         |                                   |

The "Shikoyatlar" button in the chat and in the Mini App does the same as `/complaint`. The bot can
write to the admin only after the admin has pressed Start in it.

The "Statistika" screen of the Mini App, which only the admin has, shows for each of the last 7 or 30
days in Uzbek time how many people were active (wrote to the bot or opened the Mini App), how many came
for the first time and how many games started. `/stats` gives today's numbers and a button that opens
the screen; without a Mini App it lists the last 7 days. With
`/broadcast` the admin writes one message, text or a photo, video or file, and confirms it; the bot
then copies it to every user, about 20 a second, and reports how many it reached. People who blocked
the bot, or only opened the Mini App and never pressed Start, cannot get it. The admin's menu lists
these commands after the admin has pressed Start in the bot and the bot has restarted.

The "Foydalanuvchilar" screen of the Mini App, which only the admin has, lists the people who pressed
Start in the bot and, separately, those who only opened the Mini App. A tap on someone opens the chat
with them. Telegram allows that only for people with a username; for the others the bot sends the admin
a message with a link to the profile. The third list has the people who only wrote in a group, and those
who came before 28 December 2026, when this began to be recorded, if it is not known whether they
pressed Start. They move to the right list when they write to the bot. `/users` in the bot tells how
many people are in each list and has a button that opens the screen.

Every morning at 09:00 Uzbek time the bot also sends the admin yesterday's numbers with that button. If the server was down at 09:00, the report comes when it is back up.

The first time someone presses Start, even through an invitation link, the bot also sends the rules.
After that they come with `/rules`, the "Qoidalar" button in the chat, or the "Qoidalar" screen of the
Mini App.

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

## Deployment

Production runs on [Railway](https://railway.com): a PostgreSQL database and one service, `app`, in which
a single process serves the API and the Mini App and receives the bot's messages. Every push to `main`
builds and starts a new version. The old version keeps running if the build, a migration or the check of
`/health` fails.

`railpack.json` says how to build and start the service, and `.railway/railway.ts` describes the project.

1. Stop the bot on your computer. Telegram lets only one process use a token.
2. Create the project (the Railway command line tool asks you to sign in with a browser):

   ```powershell
   npm install --global @railway/cli
   npm --prefix .railway install
   railway login
   railway init --name uno
   railway config apply
   ```

   Railway needs access to the GitHub repository. If it asks, allow it in the browser.
3. On Railway, open `app`, then Variables, and enter `BOT_TOKEN` and `ADMIN_ID`. The first start fails
   without the token.
4. In Settings, Networking, choose Generate Domain. Deploy again, so that the bot learns the address.
5. In @BotFather, open the bot's settings and set the main Mini App to `https://<the domain>`. Then restart
   `app`. From now on invitation links open the Mini App directly.

### Voice chat

Friends in private and group rooms can talk to each other. The voices go through
[LiveKit](https://cloud.livekit.io), and nothing is recorded.

1. Sign up at LiveKit, create a project, and in its settings create an API key.
2. On Railway, open `app`, then Variables, and enter `LIVEKIT_URL` (`wss://…livekit.cloud`),
   `LIVEKIT_API_KEY` and `LIVEKIT_API_SECRET`. After the restart the log says "LiveKit accepts the
   settings of the voice chat", or which value is wrong. The "Ovoz" button appears when the app is
   opened again.

To switch voice chat off, delete the three variables. LiveKit's free plan (checked in December 2026)
has 5,000 minutes a month, counted for each connected person, so four friends use up 120 in half an
hour. When they run out, joining fails until the next month and nothing is charged; the game itself is
not affected.

### Backups

Every morning at 09:00 Uzbek time the bot sends the admin the whole database in one encrypted file,
`uno-2026-12-29.backup`. It is in the chat with the bot, so it survives even if everything on Railway is
deleted.

To switch it on, open `app` on Railway, then Variables, and enter `BACKUP_PASSWORD`: at least 12
characters. After the restart the log says "Daily backups are on", and the first file comes at once if it
is past 09:00. **Keep the password somewhere outside Railway too. Without it nobody can open the files.**
A new password applies to new files only.

To see whether a file can be opened and what is in it, download it from the chat and run in `backend/`:

```powershell
python -m scripts.restore_backup C:\path\to\uno-2026-12-29.backup --check
```

To restore it after a loss:

1. On Railway, add a new, empty PostgreSQL database and copy its `DATABASE_PUBLIC_URL`.
2. Run in `backend/`. The command refuses a database that already has tables.

   ```powershell
   $env:DATABASE_URL = "postgresql://..."
   python -m scripts.restore_backup C:\path\to\uno-2026-12-29.backup
   Remove-Item Env:DATABASE_URL
   ```

3. Let `DATABASE_URL` of `app` point to the new database. What happened after the backup is lost.

Railway can also keep its own backups: open the database, then the Backups tab, and choose a schedule.
They are quicker to restore, but are deleted together with the data when the volume is wiped.

Settings that only production uses:

| Variable       | Meaning                                                                          |
| -------------- | -------------------------------------------------------------------------------- |
| `DATABASE_URL` | Address of the database. Replaces the `POSTGRES_*` values                        |
| `RUN_BOT`      | `true`: the API process also runs the bot. Set in `railpack.json`                |
| `WEB_APP_URL`  | Address of the Mini App, if it is not the domain given by Railway                |

Keep the number of replicas at 1, because each one would run the bot.

## License

[MIT](LICENSE)
