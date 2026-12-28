"""Put a backup from the bot into an empty database: `python -m scripts.restore_backup FILE`.

The database is the one in DATABASE_URL, or in the POSTGRES_* values. With `--check` nothing is
written: it only tells whether the password opens the file, and what is in it.
"""

import argparse
import asyncio
import sys
from getpass import getpass
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import URL

from app.config import DatabaseSettings
from app.services.backup import Backup, BackupError, decrypt, is_empty, load_rows

ALEMBIC_INI = Path(__file__).resolve().parents[1] / "alembic.ini"


def restore(backup: Backup, url: URL) -> None:
    if not asyncio.run(is_empty(url)):
        raise BackupError("The database is not empty. Nothing was changed: use a new, empty one.")
    config = Config(ALEMBIC_INI)
    config.attributes["url"] = url
    # The tables as they were then, their rows, and what has changed in the code since.
    command.upgrade(config, backup.contents.revision)
    asyncio.run(load_rows(url, backup))
    command.upgrade(config, "head")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("file", type=Path)
    parser.add_argument("--check", action="store_true", help="only open the file")
    arguments = parser.parse_args()
    try:
        backup = decrypt(arguments.file.read_bytes(), getpass("Backup password: ").strip())
        print(f"Backup of {backup.contents.created_at}")
        for table in backup.contents.tables:
            print(f"  {table.name}: {table.rows}")
        if not arguments.check:
            url = DatabaseSettings().url
            print(f"Restoring into {url.database} on {url.host}:{url.port}")
            restore(backup, url)
            print("Done.")
    except (BackupError, OSError) as error:
        print(error, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
