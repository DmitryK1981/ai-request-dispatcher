from __future__ import annotations

import pytest

from app.actions import (
    get_audit_log,
    get_task_for_ticket,
    list_tickets,
)
from app.db import get_connection
from app.llm.mock import MockProvider
from app.pipeline import InputValidationError, process_ingest


def test_success_creates_ticket_task_and_audit(settings, case_by_id) -> None:
    case = case_by_id["01_full_order"]
    response = process_ingest(
        settings=settings,
        provider=MockProvider(),
        text=case["text"],
        as_of_date="2026-11-30",
    )

    assert response["status"] == "processed"
    assert response["result"]["category"] == "new_order"
    assert response["result"]["escalate"] is False
    assert response["task"] is not None
    assert response["duplicate"] is False

    with get_connection(settings.db_path) as conn:
        tickets = list_tickets(conn)
        ticket = tickets[0]
        task = get_task_for_ticket(conn, ticket["id"])
        audit = get_audit_log(conn, response["request_id"])

    assert ticket["summary"]
    assert ticket["fields"]["phone"] == "+7 999 123-45-67"
    assert task is not None and task["status"] == "open"
    assert len(audit) == 1
    assert audit[0]["status"] == "success"
    assert audit[0]["raw_text"] == case["text"]
    assert audit[0]["raw_output"]
    assert audit[0]["final_result_json"]
    assert audit[0]["input_tokens"] > 0
    assert audit[0]["output_tokens"] > 0


def test_missing_contact_escalates_and_creates_task(settings, case_by_id) -> None:
    case = case_by_id["03_price_no_contact"]
    response = process_ingest(
        settings=settings,
        provider=MockProvider(),
        text=case["text"],
        as_of_date="2026-11-30",
    )

    assert response["status"] == "escalated"
    assert response["result"]["escalate"] is True
    assert response["result"]["next_action"] == "route_to_human"
    assert "phone_or_email" in response["result"]["missing_fields"]
    assert response["task"] is not None
    assert "уточнения" in response["result"]["summary"].lower()

    with get_connection(settings.db_path) as conn:
        ticket = list_tickets(conn)[0]
        audit = get_audit_log(conn, response["request_id"])

    assert ticket["status"] == "escalated"
    assert audit[0]["status"] == "escalated"


def test_invalid_json_escalates_with_audit(settings, case_by_id) -> None:
    case = case_by_id["01_full_order"]
    response = process_ingest(
        settings=settings,
        provider=MockProvider(failure_mode="invalid_json"),
        text=case["text"],
        as_of_date="2026-11-30",
    )

    assert response["status"] == "escalated"
    assert response["result"]["category"] == "other"
    assert response["result"]["next_action"] == "route_to_human"
    assert response["result"]["summary"] == (
        "Автоматическая обработка не удалась, обращение передано менеджеру."
    )
    assert response["task"] is not None

    with get_connection(settings.db_path) as conn:
        audit = get_audit_log(conn, response["request_id"])
        ticket = list_tickets(conn)[0]

    assert ticket["status"] == "escalated"
    assert audit[0]["status"] == "schema_error"
    assert audit[0]["error"]
    assert audit[0]["raw_output"]


def test_refusal_is_logged_as_llm_error(settings, case_by_id) -> None:
    case = case_by_id["01_full_order"]
    response = process_ingest(
        settings=settings,
        provider=MockProvider(failure_mode="refusal"),
        text=case["text"],
        as_of_date="2026-11-30",
    )
    assert response["status"] == "escalated"

    with get_connection(settings.db_path) as conn:
        audit = get_audit_log(conn, response["request_id"])

    assert audit[0]["status"] == "llm_error"
    assert "refused" in (audit[0]["error"] or "").lower()


def test_duplicate_external_id_returns_existing_ticket(settings, case_by_id) -> None:
    case = case_by_id["01_full_order"]
    kwargs = dict(
        settings=settings,
        provider=MockProvider(),
        text=case["text"],
        external_id="web-42",
        as_of_date="2026-11-30",
    )
    first = process_ingest(**kwargs)
    second = process_ingest(**kwargs)

    assert first["duplicate"] is False
    assert second["duplicate"] is True
    assert second["request_id"] == first["request_id"]

    with get_connection(settings.db_path) as conn:
        tickets = list_tickets(conn)
        audits = get_audit_log(conn, first["request_id"])
        task_count = conn.execute("SELECT COUNT(*) FROM manager_tasks").fetchone()[0]

    assert len(tickets) == 1
    assert task_count == 1
    assert len(audits) == 2
    assert {item["status"] for item in audits} == {"success", "duplicate"}


def test_spam_creates_no_manager_task(settings, case_by_id) -> None:
    case = case_by_id["06_spam"]
    response = process_ingest(
        settings=settings,
        provider=MockProvider(),
        text=case["text"],
        as_of_date="2026-11-30",
    )

    assert response["status"] == "processed"
    assert response["result"]["next_action"] == "ignore"
    assert response["task"] is None

    with get_connection(settings.db_path) as conn:
        task_count = conn.execute("SELECT COUNT(*) FROM manager_tasks").fetchone()[0]
    assert task_count == 0


def test_complaint_is_human_routed_and_high_priority(settings, case_by_id) -> None:
    case = case_by_id["05_complaint_full"]
    response = process_ingest(
        settings=settings,
        provider=MockProvider(),
        text=case["text"],
        as_of_date="2026-11-30",
    )

    assert response["status"] == "processed"
    assert response["result"]["next_action"] == "route_to_human"
    assert response["result"]["priority"] == "high"
    assert response["task"] is not None

    with get_connection(settings.db_path) as conn:
        ticket = list_tickets(conn)[0]
        task = get_task_for_ticket(conn, ticket["id"])
    assert task is not None
    assert task["priority"] == "high"


def test_input_validation_happens_before_llm(settings) -> None:
    with pytest.raises(InputValidationError):
        process_ingest(settings=settings, provider=MockProvider(), text="   ")
    with pytest.raises(InputValidationError):
        process_ingest(
            settings=settings,
            provider=MockProvider(),
            text="x" * (settings.max_input_chars + 1),
        )
    with pytest.raises(InputValidationError):
        process_ingest(
            settings=settings,
            provider=MockProvider(),
            text="Нужна уборка",
            source="email",
        )
