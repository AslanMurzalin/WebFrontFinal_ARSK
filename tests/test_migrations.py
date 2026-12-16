import asyncio
import os
from pathlib import Path
import subprocess
import sys

from sqlalchemy import inspect
from sqlalchemy.ext.asyncio import create_async_engine

from webfront.db import Base
from webfront import models  # noqa: F401 — register all tables

ROOT = Path(__file__).resolve().parents[1]


def _run_alembic(database_url: str, *args: str) -> None:
    env = os.environ.copy()
    env["DATABASE_URL"] = database_url
    subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=ROOT,
        env=env,
        check=True,
        capture_output=True,
        text=True,
    )


def _make_database_url(path: Path) -> str:
    return "sqlite+aiosqlite:///" + path.as_posix()


def _guild_columns(database_url: str) -> set[str]:
    async def read_columns() -> set[str]:
        engine = create_async_engine(database_url)
        try:
            async with engine.connect() as connection:
                return await connection.run_sync(
                    lambda sync_connection: {
                        column["name"]
                        for column in inspect(sync_connection).get_columns("guilds")
                    }
                )
        finally:
            await engine.dispose()

    return asyncio.run(read_columns())


def test_fresh_database_migrates_to_head_and_is_repeatable(tmp_path: Path) -> None:
    database_url = _make_database_url(tmp_path / "fresh.db")
    _run_alembic(database_url, "upgrade", "head")
    _run_alembic(database_url, "upgrade", "head")
    _run_alembic(database_url, "check")

    columns = _guild_columns(database_url)
    assert "voice_node_url" in columns
    async def table_names() -> set[str]:
        engine = create_async_engine(database_url)
        try:
            async with engine.connect() as connection:
                return await connection.run_sync(
                    lambda sync_connection: set(inspect(sync_connection).get_table_names())
                )
        finally:
            await engine.dispose()

    tables = asyncio.run(table_names())
    assert {"orchestrator_runs", "orchestrator_run_events"} <= tables


def test_existing_dev_database_can_be_stamped_and_upgraded(tmp_path: Path) -> None:
    database_url = _make_database_url(tmp_path / "existing.db")

    async def create_legacy_schema() -> None:
        engine = create_async_engine(database_url)
        try:
            async with engine.begin() as connection:
                await connection.run_sync(
                    lambda sync_connection: Base.metadata.create_all(
                        sync_connection,
                        tables=[
                            table
                            for table in Base.metadata.sorted_tables
                            if table.name not in {"orchestrator_runs", "orchestrator_run_events"}
                        ],
                    )
                )
                await connection.exec_driver_sql(
                    "ALTER TABLE guilds DROP COLUMN voice_node_url"
                )
        finally:
            await engine.dispose()

    asyncio.run(create_legacy_schema())
    assert "voice_node_url" not in _guild_columns(database_url)

    _run_alembic(database_url, "stamp", "fa9ee6c4e919")
    _run_alembic(database_url, "upgrade", "head")

    assert "voice_node_url" in _guild_columns(database_url)
