"""Local development database without Docker: `python -m scripts.dev_db start|stop|status`.

Runs a private PostgreSQL server from the installed programs, with its data in `.postgres/`.
It does not touch a PostgreSQL service that is already running on the computer.
"""

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from app.config import ENV_FILE, DatabaseSettings

DATA = ENV_FILE.with_name(".postgres")


def find_program(name: str) -> str:
    if found := shutil.which(name):
        return found
    installed = Path(os.environ.get("PROGRAMFILES", "")).glob(f"PostgreSQL/*/bin/{name}.exe")
    versions = {int(p.parts[-3]): p for p in installed if p.parts[-3].isdigit()}
    if not versions:
        sys.exit(f"{name} not found. Install PostgreSQL 16 or newer.")
    return str(versions[max(versions)])


def pg_ctl(*args: str) -> int:
    # Without DEVNULL the server would keep this terminal's output open.
    return subprocess.run(
        [find_program("pg_ctl"), "-D", str(DATA), *args],
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    ).returncode


def is_running() -> bool:
    return pg_ctl("status") == 0


def create(settings: DatabaseSettings, password: str) -> None:
    with tempfile.TemporaryDirectory() as folder:
        password_file = Path(folder) / "password"
        password_file.write_text(password, encoding="utf-8")
        subprocess.run(
            [
                find_program("initdb"),
                f"--pgdata={DATA}",
                f"--username={settings.user}",
                f"--pwfile={password_file}",
                "--auth=scram-sha-256",
                "--encoding=UTF8",
                "--locale=C",
            ],
            check=True,
            stdout=subprocess.DEVNULL,
        )


def start() -> None:
    settings = DatabaseSettings()
    if settings.password is None:
        sys.exit("Set POSTGRES_PASSWORD in .env first.")
    password = settings.password.get_secret_value()
    if not (DATA / "PG_VERSION").exists():
        create(settings, password)
    if not is_running():
        log = DATA / "server.log"
        options = f"-p {settings.port} -c listen_addresses=127.0.0.1"
        if pg_ctl("-w", "-t", "30", "-l", str(log), "-o", options, "start") != 0:
            sys.exit(f"PostgreSQL did not start, see {log}")
    result = subprocess.run(
        [
            find_program("createdb"),
            "--host=127.0.0.1",
            f"--port={settings.port}",
            f"--username={settings.user}",
            "--no-password",
            settings.db,
        ],
        env={**os.environ, "PGPASSWORD": password, "LC_ALL": "C"},
        capture_output=True,
        text=True,
    )
    if result.returncode != 0 and "already exists" not in result.stderr:
        sys.exit(result.stderr)
    print(f"Database is running on 127.0.0.1:{settings.port}")


def stop() -> None:
    if is_running() and pg_ctl("-w", "-t", "30", "-m", "fast", "stop") != 0:
        sys.exit("PostgreSQL did not stop")
    print("Database is stopped")


def main() -> None:
    parser = argparse.ArgumentParser(description="Local development database")
    parser.add_argument("action", choices=["start", "stop", "status"])
    action = parser.parse_args().action
    if action == "start":
        start()
    elif action == "stop":
        stop()
    else:
        print("running" if is_running() else "stopped")


if __name__ == "__main__":
    main()
