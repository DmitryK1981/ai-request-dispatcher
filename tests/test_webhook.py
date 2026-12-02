from __future__ import annotations

import json
import threading
from dataclasses import replace
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from app.actions import get_webhook_outbox
from app.config import Settings
from app.db import get_connection
from app.llm.mock import MockProvider
from app.pipeline import process_ingest
from app.webhook import deliver_pending_webhooks, sign_payload


@pytest.fixture
def webhook_receiver():
    state = {"status": 200, "requests": []}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            length = int(self.headers.get("Content-Length", "0"))
            body = self.rfile.read(length)
            headers = {key.lower(): value for key, value in self.headers.items()}
            state["requests"].append({"headers": headers, "body": body})
            status = state["status"]
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"ok": true}')

        def log_message(self, format, *args):  # noqa: A002
            return

    server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield {
            "url": f"http://127.0.0.1:{server.server_port}/hook",
            "state": state,
        }
    finally:
        server.shutdown()
        thread.join(timeout=5)
        server.server_close()


def _with_webhook(settings: Settings, receiver, *, skip_spam: bool = True) -> Settings:
    return replace(
        settings,
        webhook_url=receiver["url"],
        webhook_secret="test-secret",
        webhook_timeout_seconds=5.0,
        webhook_skip_spam=skip_spam,
    )


def _outbox(settings: Settings) -> list[dict]:
    with get_connection(settings.db_path) as conn:
        return [
            dict(row)
            for row in conn.execute(
                "SELECT * FROM webhook_outbox ORDER BY rowid"
            ).fetchall()
        ]


def test_webhook_delivers_signed_payload(
    settings, case_by_id, webhook_receiver
) -> None:
    webhook_settings = _with_webhook(settings, webhook_receiver)
    response = process_ingest(
        settings=webhook_settings,
        provider=MockProvider(),
        text=case_by_id["01_full_order"]["text"],
        as_of_date="2026-11-30",
    )

    assert response["status"] == "processed"
    requests = webhook_receiver["state"]["requests"]
    assert len(requests) == 1

    request = requests[0]
    payload = json.loads(request["body"].decode("utf-8"))
    assert payload["event_type"] == "ticket.created"
    assert payload["status"] == "processed"
    assert payload["category"] == "new_order"
    assert payload["requires_human"] is False
    assert payload["task"]["id"] == response["task"]["id"]
    assert payload["fields"]["phone"] == "+7 999 123-45-67"

    assert request["headers"]["idempotency-key"] == payload["event_id"]
    assert request["headers"]["x-webhook-event"] == "ticket.created"
    assert request["headers"]["x-webhook-schema"] == "1"
    assert request["headers"]["x-webhook-signature"] == sign_payload(
        "test-secret", request["body"]
    )

    rows = _outbox(webhook_settings)
    assert len(rows) == 1
    assert rows[0]["status"] == "sent"
    assert rows[0]["attempts"] == 1
    assert rows[0]["sent_at"]
    assert rows[0]["last_error"] is None
    assert json.loads(rows[0]["payload_json"]) == payload


def test_webhook_escalation_event(settings, case_by_id, webhook_receiver) -> None:
    webhook_settings = _with_webhook(settings, webhook_receiver)
    response = process_ingest(
        settings=webhook_settings,
        provider=MockProvider(),
        text=case_by_id["03_price_no_contact"]["text"],
        as_of_date="2026-11-30",
    )
    assert response["status"] == "escalated"

    requests = webhook_receiver["state"]["requests"]
    assert len(requests) == 1
    payload = json.loads(requests[0]["body"].decode("utf-8"))
    assert payload["event_type"] == "ticket.escalated"
    assert payload["status"] == "escalated"
    assert payload["requires_human"] is True
    assert payload["category"] == "price_inquiry"


def test_webhook_skips_spam_by_default(settings, case_by_id, webhook_receiver) -> None:
    webhook_settings = _with_webhook(settings, webhook_receiver)
    process_ingest(
        settings=webhook_settings,
        provider=MockProvider(),
        text=case_by_id["06_spam"]["text"],
        as_of_date="2026-11-30",
    )
    assert webhook_receiver["state"]["requests"] == []
    assert _outbox(webhook_settings) == []


def test_webhook_can_send_spam_if_disabled_skip(
    settings, case_by_id, webhook_receiver
) -> None:
    webhook_settings = _with_webhook(settings, webhook_receiver, skip_spam=False)
    process_ingest(
        settings=webhook_settings,
        provider=MockProvider(),
        text=case_by_id["06_spam"]["text"],
        as_of_date="2026-11-30",
    )
    requests = webhook_receiver["state"]["requests"]
    assert len(requests) == 1
    payload = json.loads(requests[0]["body"].decode("utf-8"))
    assert payload["category"] == "spam"
    assert payload["task"] is None


def test_webhook_disabled_without_url(settings, case_by_id, webhook_receiver) -> None:
    process_ingest(
        settings=settings,
        provider=MockProvider(),
        text=case_by_id["01_full_order"]["text"],
        as_of_date="2026-11-30",
    )
    assert webhook_receiver["state"]["requests"] == []
    assert _outbox(settings) == []


def test_webhook_failure_is_audited_and_retryable(
    settings, case_by_id, webhook_receiver
) -> None:
    webhook_settings = _with_webhook(settings, webhook_receiver)
    webhook_receiver["state"]["status"] = 500

    response = process_ingest(
        settings=webhook_settings,
        provider=MockProvider(),
        text=case_by_id["01_full_order"]["text"],
        as_of_date="2026-11-30",
    )
    assert response["status"] == "processed"

    rows = _outbox(webhook_settings)
    assert len(rows) == 1
    assert rows[0]["status"] == "failed"
    assert rows[0]["attempts"] == 1
    assert rows[0]["last_error"] == "HTTP 500"
    assert len(webhook_receiver["state"]["requests"]) == 1

    webhook_receiver["state"]["status"] = 200
    results = deliver_pending_webhooks(webhook_settings)
    assert len(results) == 1
    assert results[0]["status"] == "sent"
    assert len(webhook_receiver["state"]["requests"]) == 2

    rows = _outbox(webhook_settings)
    assert rows[0]["status"] == "sent"
    assert rows[0]["attempts"] == 2
    assert rows[0]["last_error"] is None
    assert rows[0]["sent_at"]


def test_webhook_outbox_row_is_retrievable_by_id(
    settings, case_by_id, webhook_receiver
) -> None:
    webhook_settings = _with_webhook(settings, webhook_receiver)
    process_ingest(
        settings=webhook_settings,
        provider=MockProvider(),
        text=case_by_id["01_full_order"]["text"],
        as_of_date="2026-11-30",
    )
    rows = _outbox(webhook_settings)
    with get_connection(webhook_settings.db_path) as conn:
        row = get_webhook_outbox(conn, rows[0]["id"])
    assert row is not None
    assert row["event_id"] == rows[0]["event_id"]


def test_webhook_url_validation() -> None:
    with pytest.raises(ValueError):
        Settings(webhook_url="ftp://example.com/hook").validate()
    with pytest.raises(ValueError):
        Settings(
            webhook_url="https://example.com/hook",
            webhook_timeout_seconds=0,
        ).validate()
