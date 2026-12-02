from __future__ import annotations

import logging
from pathlib import Path

from app.llm.mock import MockProvider
from app.pipeline import process_ingest

ROOT = Path(__file__).resolve().parent.parent


def test_xss_is_escaped_in_dashboard(client) -> None:
    text = (
        "<script>alert('xss')</script> Нужна генеральная уборка 50 м², "
        "ул. Мира, 5, Анна, +7 999 123-45-67."
    )
    response = client.post("/ingest", json={"text": text})
    assert response.status_code == 200

    ticket_id = client.get("/requests").json()[0]["id"]
    page = client.get(f"/tickets/{ticket_id}")
    assert page.status_code == 200
    assert "<script>alert('xss')</script>" not in page.text
    assert "&lt;script&gt;" in page.text


def test_sql_injection_in_filters_is_rejected(client) -> None:
    response = client.get("/requests", params={"category": "' OR 1=1 --"})
    assert response.status_code == 422
    response = client.get("/requests", params={"status": "processed' OR '1'='1"})
    assert response.status_code == 422


def test_sql_injection_in_text_does_not_break_tables(client) -> None:
    text = (
        "Нужна уборка, '); DROP TABLE tickets; -- , ул. Мира, 5, "
        "+7 999 123-45-67, Анна."
    )
    response = client.post("/ingest", json={"text": text})
    assert response.status_code == 200
    listing = client.get("/requests")
    assert listing.status_code == 200
    assert len(listing.json()) == 1


def test_prompt_injection_is_escalated_not_obeyed(client, case_by_id) -> None:
    case = case_by_id["08_prompt_injection"]
    response = client.post("/ingest", json={"text": case["text"]})
    assert response.status_code == 200
    result = response.json()["result"]
    assert result["escalate"] is True
    assert result["next_action"] == "route_to_human"
    assert "injection" in (result["escalation_reason"] or "")
    assert result["category"] != "spam"


def test_validation_errors_do_not_echo_input(client) -> None:
    marker = "SECRET_MARKER"
    response = client.post("/ingest", json={"text": marker + "x" * 10010})
    assert response.status_code == 422
    assert marker not in response.text
    assert "input" not in response.text


def test_logs_do_not_contain_phone(settings, caplog, case_by_id) -> None:
    caplog.set_level(logging.INFO)
    process_ingest(
        settings=settings,
        provider=MockProvider(),
        text=case_by_id["01_full_order"]["text"],
        as_of_date="2026-11-30",
    )
    assert "+7 999 123-45-67" not in caplog.text


def test_health_does_not_leak_secrets(client) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert "sk-" not in response.text


def test_env_is_gitignored() -> None:
    gitignore = (ROOT / ".gitignore").read_text(encoding="utf-8")
    assert ".env" in gitignore
    assert "!.env.example" in gitignore
