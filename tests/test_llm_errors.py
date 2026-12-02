from __future__ import annotations

import pytest

from app.actions import get_audit_log, get_task_for_ticket, list_tickets
from app.db import get_connection
from app.llm.mock import MockProvider
from app.pipeline import process_ingest


@pytest.mark.parametrize(
    ("failure_mode", "audit_status"),
    [
        ("invalid_json", "schema_error"),
        ("empty", "schema_error"),
        ("refusal", "llm_error"),
        ("timeout", "llm_error"),
    ],
)
def test_llm_failure_is_safe_and_audited(
    settings, case_by_id, failure_mode: str, audit_status: str
) -> None:
    case = case_by_id["01_full_order"]
    response = process_ingest(
        settings=settings,
        provider=MockProvider(failure_mode=failure_mode),
        text=case["text"],
        as_of_date="2026-11-30",
    )

    assert response["status"] == "escalated"
    assert response["result"]["category"] == "other"
    assert response["result"]["escalate"] is True
    assert response["result"]["next_action"] == "route_to_human"
    assert response["task"] is not None

    with get_connection(settings.db_path) as conn:
        ticket = list_tickets(conn)[0]
        task = get_task_for_ticket(conn, ticket["id"])
        audit = get_audit_log(conn, response["request_id"])

    assert ticket["status"] == "escalated"
    assert task is not None and task["status"] == "open"
    assert len(audit) == 1
    assert audit[0]["status"] == audit_status
    assert audit[0]["error"]
    assert audit[0]["final_result_json"]
