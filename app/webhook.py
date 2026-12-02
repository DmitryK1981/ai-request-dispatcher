"""Outbound webhook integration with a durable SQLite outbox.

The payload is built from the safe post-QC ticket, not from raw LLM output.
Delivery is best-effort and synchronous after the DB commit; failures remain
in `webhook_outbox` and can be retried with `python -m app.cli webhook-retry`.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
import urllib.error
import urllib.request
import uuid
from typing import Any

from .actions import (
    get_webhook_outbox,
    list_webhook_outbox,
    update_webhook_outbox,
)
from .config import Settings
from .db import get_connection
from .schemas import Category, FinalResult, NextAction
from .timeutil import now_moscow

logger = logging.getLogger(__name__)

SCHEMA_VERSION = "1"
USER_AGENT = "AI-Dispatcher-MVP/0.1"


def _id(prefix: str) -> str:
    return prefix + uuid.uuid4().hex[:20]


def build_payload(
    *,
    event_id: str,
    ticket_id: str,
    request_id: str,
    source: str,
    status: str,
    final: FinalResult,
    task_payload: dict[str, Any] | None,
    occurred_at: str,
) -> dict[str, Any]:
    requires_human = final.escalate or final.next_action == NextAction.ROUTE_TO_HUMAN
    event_type = "ticket.escalated" if final.escalate else "ticket.created"

    task = None
    if task_payload is not None:
        task = {
            "id": task_payload["id"],
            "title": task_payload["title"],
            "priority": task_payload["priority"],
            "assigned_to": task_payload["assigned_to"],
            "status": task_payload["status"],
        }

    return {
        "event_id": event_id,
        "event_type": event_type,
        "schema_version": SCHEMA_VERSION,
        "occurred_at": occurred_at,
        "ticket_id": ticket_id,
        "request_id": request_id,
        "source": source,
        "status": status,
        "category": final.category.value,
        "priority": final.priority.value,
        "next_action": final.next_action.value,
        "confidence": final.confidence.value,
        "escalate": final.escalate,
        "escalation_reason": final.escalation_reason,
        "missing_fields": final.missing_fields,
        "requires_human": requires_human,
        "summary": final.summary,
        "fields": final.fields.model_dump(mode="json", exclude_none=True),
        "task": task,
    }


def build_outbox_row(
    settings: Settings,
    final: FinalResult,
    task_payload: dict[str, Any] | None,
    *,
    status: str,
    ticket_id: str,
    request_id: str,
    source: str,
    created_at: str,
) -> dict[str, Any] | None:
    if not settings.webhook_url:
        return None
    if (
        settings.webhook_skip_spam
        and final.category == Category.SPAM
        and final.next_action == NextAction.IGNORE
    ):
        return None

    event_id = _id("wh_")
    payload = build_payload(
        event_id=event_id,
        ticket_id=ticket_id,
        request_id=request_id,
        source=source,
        status=status,
        final=final,
        task_payload=task_payload,
        occurred_at=created_at,
    )
    payload_json = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    return {
        "id": _id("out_"),
        "event_id": event_id,
        "event_type": payload["event_type"],
        "ticket_id": ticket_id,
        "payload_json": payload_json,
        "status": "pending",
        "attempts": 0,
        "last_error": None,
        "created_at": created_at,
        "sent_at": None,
    }


def sign_payload(secret: str | None, body: bytes) -> str | None:
    if not secret:
        return None
    digest = hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    return f"sha256={digest}"


def post_webhook(
    settings: Settings,
    *,
    event_id: str,
    event_type: str,
    body: bytes,
) -> tuple[bool, int | None, str | None]:
    if not settings.webhook_url:
        return False, None, "webhook disabled"

    headers = {
        "Content-Type": "application/json",
        "User-Agent": USER_AGENT,
        "Idempotency-Key": event_id,
        "X-Webhook-Event": event_type,
        "X-Webhook-Schema": SCHEMA_VERSION,
    }
    signature = sign_payload(settings.webhook_secret, body)
    if signature:
        headers["X-Webhook-Signature"] = signature

    request = urllib.request.Request(
        settings.webhook_url,
        data=body,
        headers=headers,
        method="POST",
    )
    try:
        with urllib.request.urlopen(
            request, timeout=settings.webhook_timeout_seconds
        ) as response:
            status = int(response.status)
            return (
                200 <= status < 300,
                status,
                None if 200 <= status < 300 else f"HTTP {status}",
            )
    except urllib.error.HTTPError as exc:
        return False, int(exc.code), f"HTTP {exc.code}"
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        return False, None, type(exc).__name__
    except Exception as exc:  # noqa: BLE001 - never break ingest on webhook
        return False, None, type(exc).__name__


def deliver_outbox(settings: Settings, outbox_id: str) -> dict[str, Any]:
    if not settings.webhook_url:
        return {"outbox_id": outbox_id, "status": "disabled"}

    with get_connection(settings.db_path) as conn:
        row = get_webhook_outbox(conn, outbox_id)
    if row is None:
        return {"outbox_id": outbox_id, "status": "missing"}
    if row["status"] == "sent":
        return {"outbox_id": outbox_id, "status": "sent"}

    body = row["payload_json"].encode("utf-8")
    ok, http_status, error = post_webhook(
        settings,
        event_id=row["event_id"],
        event_type=row["event_type"],
        body=body,
    )
    attempts = int(row["attempts"] or 0) + 1
    status = "sent" if ok else "failed"
    sent_at = now_moscow() if ok else None
    last_error = None if ok else error

    with get_connection(settings.db_path) as conn:
        update_webhook_outbox(
            conn,
            outbox_id,
            status=status,
            attempts=attempts,
            last_error=last_error,
            sent_at=sent_at,
        )

    logger.info(
        "webhook event_id=%s status=%s http=%s attempts=%s",
        row["event_id"],
        status,
        http_status,
        attempts,
    )
    return {
        "outbox_id": outbox_id,
        "event_id": row["event_id"],
        "status": status,
        "http_status": http_status,
        "error": error,
        "attempts": attempts,
    }


def deliver_pending_webhooks(
    settings: Settings, limit: int = 50
) -> list[dict[str, Any]]:
    if not settings.webhook_url:
        return []

    with get_connection(settings.db_path) as conn:
        rows = list_webhook_outbox(conn, limit=limit)
    return [deliver_outbox(settings, row["id"]) for row in rows]
