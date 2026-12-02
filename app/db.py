"""SQLite helpers: schema init and short-lived connections."""

from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

SCHEMA_PATH = Path(__file__).resolve().parent / "schema.sql"


def _ensure_column(
    connection: sqlite3.Connection, table: str, column: str, ddl: str
) -> None:
    columns = {
        row[1] for row in connection.execute(f"PRAGMA table_info({table})").fetchall()
    }
    if column not in columns:
        connection.execute(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}")


def _migrate_task_workflow(connection: sqlite3.Connection) -> None:
    """Add task lifecycle columns/events to an existing database."""
    _ensure_column(connection, "manager_tasks", "updated_at", "TEXT")
    _ensure_column(connection, "manager_tasks", "closed_at", "TEXT")
    _ensure_column(connection, "manager_tasks", "closed_by", "TEXT")
    connection.execute(
        "UPDATE manager_tasks SET updated_at = created_at WHERE updated_at IS NULL"
    )
    connection.execute(
        "INSERT INTO task_events (id, task_id, action, actor, note, created_at) "
        "SELECT 'evt_bootstrap_' || mt.id, mt.id, 'created', 'system', "
        "'Задача создана до включения журнала', mt.created_at "
        "FROM manager_tasks mt "
        "WHERE NOT EXISTS "
        "(SELECT 1 FROM task_events e WHERE e.task_id = mt.id)"
    )


def init_db(db_path: Path) -> None:
    db_path = Path(db_path)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(str(db_path), timeout=5)
    try:
        connection.execute("PRAGMA journal_mode = WAL")
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 5000")
        connection.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))
        _migrate_task_workflow(connection)
        connection.commit()
    finally:
        connection.close()


@contextmanager
def get_connection(db_path: Path) -> Iterator[sqlite3.Connection]:
    connection = sqlite3.connect(str(db_path), timeout=5)
    connection.row_factory = sqlite3.Row
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA busy_timeout = 5000")
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()
