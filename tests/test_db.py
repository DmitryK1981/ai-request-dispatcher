from __future__ import annotations

import sqlite3

import pytest

from app.actions import insert_ticket
from app.db import get_connection, init_db


def ticket_dict(ticket_id: str, request_id: str, external_id: str) -> dict:
    return {
        "id": ticket_id,
        "request_id": request_id,
        "external_id": external_id,
        "source": "website",
        "category": "new_order",
        "summary": "summary",
        "original_summary": "summary",
        "priority": "medium",
        "next_action": "create_task",
        "fields_json": "{}",
        "confidence": "high",
        "escalate": 0,
        "escalation_reason": None,
        "missing_fields_json": "[]",
        "status": "processed",
        "created_at": "2026-11-30T12:00:00+03:00",
    }


def test_init_db_is_idempotent(tmp_path) -> None:
    db_path = tmp_path / "db.sqlite"
    init_db(db_path)
    init_db(db_path)

    with get_connection(db_path) as conn:
        tables = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            ).fetchall()
        }
        indexes = {
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'index'"
            ).fetchall()
        }

    assert {"tickets", "manager_tasks", "audit_log", "task_events"}.issubset(tables)
    assert "idx_tickets_external" in indexes
    assert "idx_audit_request" in indexes
    assert "idx_task_events_task" in indexes


def test_task_workflow_migration(tmp_path) -> None:
    db_path = tmp_path / "old.sqlite"
    connection = sqlite3.connect(db_path)
    try:
        connection.execute(
            "CREATE TABLE manager_tasks ("
            "id TEXT PRIMARY KEY, ticket_id TEXT NOT NULL, title TEXT NOT NULL, "
            "description TEXT NOT NULL, priority TEXT NOT NULL, "
            "assigned_to TEXT NOT NULL DEFAULT 'manager', "
            "status TEXT NOT NULL DEFAULT 'open', created_at TEXT NOT NULL)"
        )
        connection.execute(
            "INSERT INTO manager_tasks "
            "(id, ticket_id, title, description, priority, assigned_to, status, created_at) "
            "VALUES ('task_old', 'ticket_old', 'old', 'old', 'medium', 'manager', "
            "'open', '2026-11-30T12:00:00+03:00')"
        )
        connection.commit()
    finally:
        connection.close()

    init_db(db_path)

    with get_connection(db_path) as conn:
        columns = {
            row[1]
            for row in conn.execute("PRAGMA table_info(manager_tasks)").fetchall()
        }
        task = conn.execute(
            "SELECT updated_at FROM manager_tasks WHERE id = 'task_old'"
        ).fetchone()
        events = conn.execute(
            "SELECT action, actor FROM task_events WHERE task_id = 'task_old'"
        ).fetchall()

    assert {"updated_at", "closed_at", "closed_by"}.issubset(columns)
    assert task["updated_at"] == "2026-11-30T12:00:00+03:00"
    assert len(events) == 1
    assert events[0]["action"] == "created"
    assert events[0]["actor"] == "system"


def test_external_id_is_unique_per_source(tmp_path) -> None:
    db_path = tmp_path / "db.sqlite"
    init_db(db_path)

    with get_connection(db_path) as conn:
        insert_ticket(conn, ticket_dict("t1", "r1", "ext-1"))
        with pytest.raises(sqlite3.IntegrityError):
            insert_ticket(conn, ticket_dict("t2", "r2", "ext-1"))

    with get_connection(db_path) as conn:
        count = conn.execute("SELECT COUNT(*) FROM tickets").fetchone()[0]
    assert count == 1


def test_transaction_rolls_back_on_error(tmp_path) -> None:
    db_path = tmp_path / "db.sqlite"
    init_db(db_path)

    with pytest.raises(RuntimeError):
        with get_connection(db_path) as conn:
            insert_ticket(conn, ticket_dict("t1", "r1", "ext-1"))
            raise RuntimeError("boom")

    with get_connection(db_path) as conn:
        count = conn.execute("SELECT COUNT(*) FROM tickets").fetchone()[0]
    assert count == 0
