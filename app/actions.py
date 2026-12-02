"""Persistence helpers. Every query is parameterised."""

from __future__ import annotations

import json
import sqlite3
import uuid
from typing import Any

from .timeutil import now_moscow

TICKET_COLUMNS = (
    "id",
    "request_id",
    "external_id",
    "source",
    "category",
    "summary",
    "original_summary",
    "priority",
    "next_action",
    "fields_json",
    "confidence",
    "escalate",
    "escalation_reason",
    "missing_fields_json",
    "status",
    "created_at",
)

TASK_COLUMNS = (
    "id",
    "ticket_id",
    "title",
    "description",
    "priority",
    "assigned_to",
    "status",
    "created_at",
    "updated_at",
    "closed_at",
    "closed_by",
)

TASK_EVENT_COLUMNS = (
    "id",
    "task_id",
    "action",
    "actor",
    "note",
    "created_at",
)

WEBHOOK_COLUMNS = (
    "id",
    "event_id",
    "event_type",
    "ticket_id",
    "payload_json",
    "status",
    "attempts",
    "last_error",
    "created_at",
    "sent_at",
)

AUDIT_COLUMNS = (
    "id",
    "request_id",
    "received_at",
    "source",
    "raw_text",
    "status",
    "model",
    "prompt_version",
    "as_of_date",
    "response_format",
    "temperature_sent",
    "reasoning_effort",
    "stop_reason",
    "raw_output",
    "parsed_result_json",
    "final_result_json",
    "reason_code",
    "error",
    "latency_ms",
    "input_tokens",
    "output_tokens",
    "created_at",
)


def _loads(value: str | None, default: Any) -> Any:
    if not value:
        return default
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return default


def _parse_ticket(row: sqlite3.Row | None) -> dict[str, Any] | None:
    if row is None:
        return None
    data = dict(row)
    data["fields"] = _loads(data.pop("fields_json", None), {})
    data["missing_fields"] = _loads(data.pop("missing_fields_json", None), [])
    data["escalate"] = bool(data.get("escalate"))
    return data


def find_ticket_by_external_id(
    conn: sqlite3.Connection, source: str, external_id: str
) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT * FROM tickets WHERE source = ? AND external_id = ?",
        (source, external_id),
    ).fetchone()
    return _parse_ticket(row)


def get_ticket(conn: sqlite3.Connection, ticket_id: str) -> dict[str, Any] | None:
    row = conn.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
    return _parse_ticket(row)


def get_ticket_by_request_id(
    conn: sqlite3.Connection, request_id: str
) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT * FROM tickets WHERE request_id = ?", (request_id,)
    ).fetchone()
    return _parse_ticket(row)


def get_task_for_ticket(
    conn: sqlite3.Connection, ticket_id: str
) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT * FROM manager_tasks WHERE ticket_id = ? "
        "ORDER BY created_at DESC, id DESC LIMIT 1",
        (ticket_id,),
    ).fetchone()
    return dict(row) if row is not None else None


def get_task(conn: sqlite3.Connection, task_id: str) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT * FROM manager_tasks WHERE id = ?", (task_id,)
    ).fetchone()
    return dict(row) if row is not None else None


def list_task_events(conn: sqlite3.Connection, task_id: str) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT * FROM task_events WHERE task_id = ? ORDER BY rowid ASC",
        (task_id,),
    ).fetchall()
    return [dict(row) for row in rows]


def insert_task_event(
    conn: sqlite3.Connection,
    task_id: str,
    action: str,
    actor: str,
    note: str | None,
    created_at: str,
) -> dict[str, Any]:
    event = {
        "id": "evt_" + uuid.uuid4().hex[:16],
        "task_id": task_id,
        "action": action,
        "actor": actor,
        "note": note,
        "created_at": created_at,
    }
    placeholders = ", ".join("?" for _ in TASK_EVENT_COLUMNS)
    columns = ", ".join(TASK_EVENT_COLUMNS)
    conn.execute(
        f"INSERT INTO task_events ({columns}) VALUES ({placeholders})",
        tuple(event[column] for column in TASK_EVENT_COLUMNS),
    )
    return event


def assign_task(
    conn: sqlite3.Connection,
    task_id: str,
    assigned_to: str,
    actor: str = "local",
    note: str | None = None,
) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    task = get_task(conn, task_id)
    if task is None:
        return None, None
    now = now_moscow()
    conn.execute(
        "UPDATE manager_tasks SET assigned_to = ?, updated_at = ? WHERE id = ?",
        (assigned_to, now, task_id),
    )
    event = insert_task_event(
        conn,
        task_id,
        "assigned",
        actor,
        note or f"Исполнитель: {assigned_to}",
        now,
    )
    return get_task(conn, task_id), event


def close_task(
    conn: sqlite3.Connection,
    task_id: str,
    actor: str = "local",
    note: str | None = None,
) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    task = get_task(conn, task_id)
    if task is None:
        return None, None
    if task["status"] == "closed":
        return task, None
    now = now_moscow()
    conn.execute(
        "UPDATE manager_tasks SET status = 'closed', closed_at = ?, "
        "closed_by = ?, updated_at = ? WHERE id = ?",
        (now, actor, now, task_id),
    )
    event = insert_task_event(
        conn,
        task_id,
        "closed",
        actor,
        note or "Задача закрыта",
        now,
    )
    return get_task(conn, task_id), event


def reopen_task(
    conn: sqlite3.Connection,
    task_id: str,
    actor: str = "local",
    note: str | None = None,
) -> tuple[dict[str, Any] | None, dict[str, Any] | None]:
    task = get_task(conn, task_id)
    if task is None:
        return None, None
    if task["status"] != "closed":
        return task, None
    now = now_moscow()
    conn.execute(
        "UPDATE manager_tasks SET status = 'open', closed_at = NULL, "
        "closed_by = NULL, updated_at = ? WHERE id = ?",
        (now, task_id),
    )
    event = insert_task_event(
        conn,
        task_id,
        "reopened",
        actor,
        note or "Задача открыта повторно",
        now,
    )
    return get_task(conn, task_id), event


def list_tickets(
    conn: sqlite3.Connection,
    *,
    status: str | None = None,
    category: str | None = None,
    human_only: bool = False,
    limit: int = 50,
) -> list[dict[str, Any]]:
    clauses: list[str] = []
    params: list[Any] = []

    if status:
        clauses.append("t.status = ?")
        params.append(status)
    if category:
        clauses.append("t.category = ?")
        params.append(category)
    if human_only:
        clauses.append("(t.escalate = 1 OR t.next_action = 'route_to_human')")

    where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    sql = (
        "SELECT t.*, mt.id AS task_id, mt.title AS task_title, "
        "mt.status AS task_status, mt.assigned_to AS task_assigned_to "
        "FROM tickets t "
        "LEFT JOIN manager_tasks mt ON mt.ticket_id = t.id"
        + where
        + " ORDER BY t.created_at DESC, t.id DESC LIMIT ?"
    )
    params.append(max(1, min(int(limit), 200)))

    rows = conn.execute(sql, params).fetchall()
    parsed = [_parse_ticket(row) for row in rows]
    return [item for item in parsed if item is not None]


def get_webhook_outbox(
    conn: sqlite3.Connection, outbox_id: str
) -> dict[str, Any] | None:
    row = conn.execute(
        "SELECT * FROM webhook_outbox WHERE id = ?", (outbox_id,)
    ).fetchone()
    return dict(row) if row is not None else None


def list_webhook_outbox(
    conn: sqlite3.Connection, limit: int = 50
) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT * FROM webhook_outbox "
        "WHERE status IN ('pending', 'failed') "
        "ORDER BY created_at ASC, rowid ASC LIMIT ?",
        (max(1, min(int(limit), 200)),),
    ).fetchall()
    return [dict(row) for row in rows]


def insert_webhook_outbox(conn: sqlite3.Connection, outbox: dict[str, Any]) -> None:
    placeholders = ", ".join("?" for _ in WEBHOOK_COLUMNS)
    columns = ", ".join(WEBHOOK_COLUMNS)
    conn.execute(
        f"INSERT INTO webhook_outbox ({columns}) VALUES ({placeholders})",
        tuple(outbox[column] for column in WEBHOOK_COLUMNS),
    )


def update_webhook_outbox(
    conn: sqlite3.Connection,
    outbox_id: str,
    *,
    status: str,
    attempts: int,
    last_error: str | None,
    sent_at: str | None,
) -> None:
    conn.execute(
        "UPDATE webhook_outbox SET status = ?, attempts = ?, "
        "last_error = ?, sent_at = ? WHERE id = ?",
        (status, attempts, last_error, sent_at, outbox_id),
    )


def get_audit_log(conn: sqlite3.Connection, request_id: str) -> list[dict[str, Any]]:
    rows = conn.execute(
        "SELECT * FROM audit_log WHERE request_id = ? ORDER BY rowid ASC",
        (request_id,),
    ).fetchall()
    return [dict(row) for row in rows]


def insert_ticket(conn: sqlite3.Connection, ticket: dict[str, Any]) -> None:
    placeholders = ", ".join("?" for _ in TICKET_COLUMNS)
    columns = ", ".join(TICKET_COLUMNS)
    conn.execute(
        f"INSERT INTO tickets ({columns}) VALUES ({placeholders})",
        tuple(ticket[column] for column in TICKET_COLUMNS),
    )


def insert_task(conn: sqlite3.Connection, task: dict[str, Any]) -> None:
    placeholders = ", ".join("?" for _ in TASK_COLUMNS)
    columns = ", ".join(TASK_COLUMNS)
    conn.execute(
        f"INSERT INTO manager_tasks ({columns}) VALUES ({placeholders})",
        tuple(task[column] for column in TASK_COLUMNS),
    )


def insert_audit(conn: sqlite3.Connection, audit: dict[str, Any]) -> None:
    placeholders = ", ".join("?" for _ in AUDIT_COLUMNS)
    columns = ", ".join(AUDIT_COLUMNS)
    conn.execute(
        f"INSERT INTO audit_log ({columns}) VALUES ({placeholders})",
        tuple(audit.get(column) for column in AUDIT_COLUMNS),
    )
