"""A copy of the whole database in one encrypted file.

`pg_dump` must not be older than the server, and the hosting service decides which version there is.
So the rows are copied here, and the tables themselves come from the migrations.
"""

import asyncio
import io
import json
import os
import zipfile
from dataclasses import asdict, dataclass
from datetime import UTC, datetime

import asyncpg
from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt
from sqlalchemy import URL

from app.models import Base

MIN_PASSWORD_LENGTH = 12

# The file: this mark, the salt, the nonce, then the encrypted ZIP archive.
_MARK = b"UNOBACKUP1"
_SALT_LENGTH = 16
_NONCE_LENGTH = 12
_CONTENTS = "contents.json"


class BackupError(Exception):
    """The file cannot be opened, or not be restored here. The message is for people."""


@dataclass(frozen=True)
class Table:
    name: str
    columns: list[str]
    rows: int


@dataclass(frozen=True)
class Contents:
    revision: str
    """The migration the tables were at."""
    created_at: str
    tables: list[Table]
    """In an order in which every row comes after the rows it refers to."""

    def count(self, table: str) -> int:
        return next((t.rows for t in self.tables if t.name == table), 0)


@dataclass(frozen=True)
class Backup:
    contents: Contents
    archive: bytes


async def connect(url: URL) -> asyncpg.Connection:
    dsn = url.set(drivername="postgresql").render_as_string(hide_password=False)
    return await asyncpg.connect(dsn, timeout=10)


async def create_backup(url: URL) -> Backup:
    """Read every table as it is at one moment. The game goes on meanwhile."""
    data: dict[str, bytes] = {}
    tables = []
    connection = await connect(url)
    try:
        async with connection.transaction(isolation="repeatable_read", readonly=True):
            revision = await connection.fetchval("SELECT version_num FROM alembic_version")
            for table in Base.metadata.sorted_tables:
                columns = [column.name for column in table.columns]
                output = io.BytesIO()
                status: str = await connection.copy_from_table(
                    table.name, columns=columns, output=output
                )
                data[table.name] = output.getvalue()
                tables.append(Table(table.name, columns, rows=int(status.removeprefix("COPY "))))
    finally:
        await connection.close()
    contents = Contents(revision, datetime.now(UTC).isoformat(), tables)
    return Backup(contents, await asyncio.to_thread(_pack, contents, data))


def _pack(contents: Contents, data: dict[str, bytes]) -> bytes:
    file = io.BytesIO()
    with zipfile.ZipFile(file, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr(_CONTENTS, json.dumps(asdict(contents)))
        for name, rows in data.items():
            archive.writestr(name, rows)
    return file.getvalue()


def _cipher(password: str, salt: bytes) -> AESGCM:
    # Slow on purpose, against guessing. Takes 64 MB for a moment.
    return AESGCM(Scrypt(salt=salt, length=32, n=2**16, r=8, p=1).derive(password.encode()))


def encrypt(archive: bytes, password: str) -> bytes:
    salt, nonce = os.urandom(_SALT_LENGTH), os.urandom(_NONCE_LENGTH)
    return _MARK + salt + nonce + _cipher(password, salt).encrypt(nonce, archive, _MARK)


def decrypt(file: bytes, password: str) -> Backup:
    if not file.startswith(_MARK):
        raise BackupError("This is not a backup of the UNO bot.")
    rest = file[len(_MARK) :]
    salt, rest = rest[:_SALT_LENGTH], rest[_SALT_LENGTH:]
    nonce, encrypted = rest[:_NONCE_LENGTH], rest[_NONCE_LENGTH:]
    try:
        archive = _cipher(password, salt).decrypt(nonce, encrypted, _MARK)
    except (InvalidTag, ValueError):
        raise BackupError("The password is wrong, or the file is damaged.") from None
    with zipfile.ZipFile(io.BytesIO(archive)) as opened:
        fields = json.loads(opened.read(_CONTENTS))
    tables = [Table(**table) for table in fields.pop("tables")]
    return Backup(Contents(**fields, tables=tables), archive)


async def is_empty(url: URL) -> bool:
    connection = await connect(url)
    try:
        query = "SELECT NOT EXISTS (SELECT FROM pg_tables WHERE schemaname = 'public')"
        return bool(await connection.fetchval(query))
    finally:
        await connection.close()


async def load_rows(url: URL, backup: Backup) -> None:
    """Fill the empty tables of a database at the backup's migration: everything or nothing."""
    connection = await connect(url)
    try:
        with zipfile.ZipFile(io.BytesIO(backup.archive)) as archive:
            async with connection.transaction():
                for table in backup.contents.tables:
                    source = io.BytesIO(archive.read(table.name))
                    await connection.copy_to_table(table.name, columns=table.columns, source=source)
                await _continue_numbering(connection)
    finally:
        await connection.close()


async def _continue_numbering(connection: asyncpg.Connection) -> None:
    """New rows get IDs after the restored ones."""
    columns = await connection.fetch(
        "SELECT table_name, column_name FROM information_schema.columns "
        "WHERE table_schema = 'public' AND is_identity = 'YES'"
    )
    for table, column in columns:
        await connection.execute(
            f"SELECT setval(pg_get_serial_sequence('{table}', '{column}'), max({column})) "
            f"FROM {table} HAVING max({column}) IS NOT NULL"
        )
