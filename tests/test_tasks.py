from __future__ import annotations

from app.actions import get_task, list_task_events
from app.db import get_connection
from app.llm.mock import MockProvider
from app.pipeline import process_ingest


def _create_ticket_via_api(client, case_by_id) -> tuple[str, str]:
    response = client.post(
        "/ingest", json={"text": case_by_id["01_full_order"]["text"]}
    )
    assert response.status_code == 200
    body = response.json()
    task_id = body["task"]["id"]
    listing = client.get("/requests").json()
    ticket_id = listing[0]["id"]
    return ticket_id, task_id


def test_csrf_endpoint(client) -> None:
    response = client.get("/csrf")
    assert response.status_code == 200
    assert response.json()["csrf_token"]


def test_assign_close_reopen_form_flow(client, case_by_id) -> None:
    ticket_id, task_id = _create_ticket_via_api(client, case_by_id)
    token = client.get("/csrf").json()["csrf_token"]

    assign = client.post(
        f"/tasks/{task_id}/assign",
        data={
            "csrf_token": token,
            "assigned_to": "senior_manager",
            "note": "Передал старшему",
        },
        follow_redirects=False,
    )
    assert assign.status_code == 303

    detail = client.get(f"/requests/{ticket_id}").json()
    assert detail["task"]["assigned_to"] == "senior_manager"
    assert detail["events"][-1]["action"] == "assigned"
    assert "Передал старшему" in detail["events"][-1]["note"]

    close = client.post(
        f"/tasks/{task_id}/close",
        data={"csrf_token": token, "note": "Клиент подтвердил"},
        follow_redirects=False,
    )
    assert close.status_code == 303

    detail = client.get(f"/requests/{ticket_id}").json()
    assert detail["task"]["status"] == "closed"
    assert detail["task"]["closed_at"]
    assert detail["task"]["closed_by"] == "local"
    assert detail["events"][-1]["action"] == "closed"

    stats = client.get("/stats").json()
    assert stats["open_tasks"] == 0
    assert stats["closed_tasks"] == 1

    page = client.get(f"/tickets/{ticket_id}")
    assert page.status_code == 200
    assert "Журнал задачи" in page.text
    assert "Открыть заново" in page.text
    assert "Закрыть задачу" not in page.text

    reopen = client.post(
        f"/tasks/{task_id}/reopen",
        data={"csrf_token": token},
        follow_redirects=False,
    )
    assert reopen.status_code == 303
    detail = client.get(f"/requests/{ticket_id}").json()
    assert detail["task"]["status"] == "open"
    assert detail["task"]["closed_at"] is None
    assert detail["events"][-1]["action"] == "reopened"


def test_assign_json_with_header_csrf(client, case_by_id) -> None:
    _, task_id = _create_ticket_via_api(client, case_by_id)
    token = client.get("/csrf").json()["csrf_token"]

    response = client.post(
        f"/tasks/{task_id}/assign",
        json={"assigned_to": "manager", "actor": "api-client"},
        headers={"X-CSRF-Token": token},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["task"]["assigned_to"] == "manager"
    assert body["event"]["actor"] == "api-client"


def test_csrf_is_required(client, case_by_id) -> None:
    _, task_id = _create_ticket_via_api(client, case_by_id)
    assert (
        client.post(
            f"/tasks/{task_id}/assign", json={"assigned_to": "manager"}
        ).status_code
        == 403
    )

    token = client.get("/csrf").json()["csrf_token"]
    assert (
        client.post(
            f"/tasks/{task_id}/assign",
            json={"assigned_to": "manager"},
            headers={"X-CSRF-Token": token + "bad"},
        ).status_code
        == 403
    )


def test_assign_requires_assignee(client, case_by_id) -> None:
    _, task_id = _create_ticket_via_api(client, case_by_id)
    token = client.get("/csrf").json()["csrf_token"]
    response = client.post(
        f"/tasks/{task_id}/assign",
        data={"csrf_token": token, "assigned_to": "   "},
    )
    assert response.status_code == 422


def test_unknown_task(client) -> None:
    token = client.get("/csrf").json()["csrf_token"]
    response = client.post("/tasks/missing/close", data={"csrf_token": token})
    assert response.status_code == 404


def test_created_event_exists(settings, case_by_id) -> None:
    response = process_ingest(
        settings=settings,
        provider=MockProvider(),
        text=case_by_id["01_full_order"]["text"],
        as_of_date="2026-11-30",
    )
    with get_connection(settings.db_path) as conn:
        task = get_task(conn, response["task"]["id"])
        events = list_task_events(conn, task["id"])
        event_count = conn.execute("SELECT COUNT(*) FROM task_events").fetchone()[0]

    assert task is not None
    assert task["updated_at"] is not None
    assert task["closed_at"] is None
    assert events[0]["action"] == "created"
    assert events[0]["actor"] == "system"
    assert event_count == 1
