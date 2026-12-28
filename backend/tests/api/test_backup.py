"""The whole way: a played game, its backup, and an empty database it is restored into."""

import asyncio
from collections.abc import AsyncIterator
from pathlib import Path
from typing import Any
from uuid import uuid4

import pytest
from conftest import execute_on_server
from sqlalchemy import URL, NullPool, text
from sqlalchemy.ext.asyncio import create_async_engine

from api.helpers import Player, start_game
from app.config import DatabaseSettings
from app.models import Base
from app.services.backup import BackupError, create_backup, decrypt, encrypt
from scripts import restore_backup

PASSWORD = "a long test password"


@pytest.fixture
async def empty_database(database_url: URL) -> AsyncIterator[URL]:
    name = f"uno_test_{uuid4().hex}"
    await execute_on_server(database_url, f"CREATE DATABASE {name}")
    yield database_url.set(database=name)
    await execute_on_server(database_url, f"DROP DATABASE {name} WITH (FORCE)")


async def read_everything(url: URL) -> dict[str, list[tuple[Any, ...]]]:
    engine = create_async_engine(url, poolclass=NullPool)
    async with engine.connect() as connection:
        rows = {}
        for table in Base.metadata.sorted_tables:
            result = await connection.execute(table.select().order_by(*table.primary_key))
            rows[table.name] = [tuple(row) for row in result]
    await engine.dispose()
    return rows


async def test_a_backup_brings_everything_back(
    crowd: list[Player], database_url: URL, empty_database: URL
) -> None:
    game = await start_game(*crowd[:3])
    current = next(p for p in crowd if p.id == game["current_player_id"])
    await current.act(game["id"], "draw")
    await crowd[0].post(f"/games/{game['id']}/messages", text="Salom\t\\N 'UNO' \U0001f389\nyana")
    await crowd[1].post("/complaints", text="Shikoyat")
    before = await read_everything(database_url)

    file = encrypt((await create_backup(database_url)).archive, PASSWORD)
    backup = decrypt(file, PASSWORD)
    # Outside the running event loop, as the command does it.
    await asyncio.to_thread(restore_backup.restore, backup, empty_database)

    after = await read_everything(empty_database)
    assert after == before
    assert backup.contents.count("users") == len(before["users"]) == 6
    assert before["game_messages"] and before["game_history"] and before["complaints"]
    # Whoever comes next gets a new ID.
    engine = create_async_engine(empty_database, poolclass=NullPool)
    async with engine.begin() as connection:
        query = "INSERT INTO users (telegram_id, first_name) VALUES (777, 'Yangi') RETURNING id"
        new_id = await connection.scalar(text(query))
    await engine.dispose()
    assert new_id > max(player.id for player in crowd)


async def test_a_database_in_use_is_left_alone(database_url: URL) -> None:
    backup = await create_backup(database_url)

    with pytest.raises(BackupError, match="not empty"):
        await asyncio.to_thread(restore_backup.restore, backup, database_url)


async def test_only_the_password_opens_the_file(database_url: URL) -> None:
    file = encrypt((await create_backup(database_url)).archive, PASSWORD)

    assert b"users" not in file
    with pytest.raises(BackupError, match="password is wrong"):
        decrypt(file, "another long password")
    with pytest.raises(BackupError, match="damaged"):
        decrypt(file[:-1] + bytes([file[-1] ^ 1]), PASSWORD)
    with pytest.raises(BackupError, match="damaged"):
        decrypt(file[:20], PASSWORD)
    with pytest.raises(BackupError, match="not a backup"):
        decrypt(b"PK something else", PASSWORD)


@pytest.mark.parametrize(("typed", "code"), [(PASSWORD, 0), ("wrong password", 1)])
def test_the_command_can_only_check_the_file(
    database_url: URL,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
    typed: str,
    code: int,
) -> None:
    path = tmp_path / "uno.backup"
    path.write_bytes(encrypt(asyncio.run(create_backup(database_url)).archive, PASSWORD))
    monkeypatch.setattr("sys.argv", ["restore_backup", str(path), "--check"])
    monkeypatch.setattr(restore_backup, "getpass", lambda _: typed)
    monkeypatch.setattr(DatabaseSettings, "url", None)  # must not be needed

    assert restore_backup.main() == code

    output = capsys.readouterr()
    assert ("users: 0" in output.out) == (code == 0)
    assert ("password is wrong" in output.err) == (code == 1)
