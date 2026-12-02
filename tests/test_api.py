from __future__ import annotations


def test_ingest_json_and_read_endpoints(client, case_by_id) -> None:
    case = case_by_id["01_full_order"]
    response = client.post(
        "/ingest",
        json={"text": case["text"], "source": "website"},
    )
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "processed"
    assert body["result"]["category"] == "new_order"
    assert body["task"] is not None
    assert body["audit_id"]

    request_id = body["request_id"]
    listing = client.get("/requests")
    assert listing.status_code == 200
    tickets = listing.json()
    assert len(tickets) == 1
    ticket_id = tickets[0]["id"]

    detail = client.get(f"/requests/{ticket_id}")
    assert detail.status_code == 200
    assert detail.json()["ticket"]["id"] == ticket_id
    assert detail.json()["task"]["id"] == body["task"]["id"]
    assert detail.json()["events"][0]["action"] == "created"

    audit = client.get(f"/audit/{request_id}")
    assert audit.status_code == 200
    assert audit.json()["items"][0]["status"] == "success"

    stats = client.get("/stats")
    assert stats.status_code == 200
    assert stats.json()["total"] == 1

    health = client.get("/health")
    assert health.status_code == 200
    assert health.json()["llm_mode"] == "mock"

    dashboard = client.get("/")
    assert dashboard.status_code == 200
    assert "Входящие обращения" in dashboard.text

    ticket_page = client.get(f"/tickets/{ticket_id}")
    assert ticket_page.status_code == 200
    assert "Структурированный результат" in ticket_page.text
    assert "Аудит обработки" in ticket_page.text
    assert "Журнал задачи" in ticket_page.text
    assert "Назначить" in ticket_page.text


def test_ingest_text_plain(client, case_by_id) -> None:
    case = case_by_id["01_full_order"]
    response = client.post(
        "/ingest",
        content=case["text"],
        headers={"Content-Type": "text/plain"},
    )
    assert response.status_code == 200
    assert response.json()["status"] == "processed"


def test_ingest_validation(client, case_by_id) -> None:
    assert client.post("/ingest", json={"text": ""}).status_code == 422
    assert client.post("/ingest", json={"text": "   "}).status_code == 422
    assert client.post("/ingest", json={"text": "x" * 10001}).status_code == 422
    assert (
        client.post(
            "/ingest", json={"text": "Нужна уборка", "source": "email"}
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/ingest",
            json={"text": "Нужна уборка", "unexpected": "field"},
        ).status_code
        == 422
    )
    assert (
        client.post(
            "/ingest",
            content=case_by_id["01_full_order"]["text"],
            headers={"Content-Type": "application/xml"},
        ).status_code
        == 415
    )
    assert (
        client.post(
            "/ingest",
            content="   ",
            headers={"Content-Type": "text/plain"},
        ).status_code
        == 422
    )


def test_escalation_and_human_filter(client, case_by_id) -> None:
    case = case_by_id["03_price_no_contact"]
    response = client.post("/ingest", json={"text": case["text"]})
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "escalated"
    assert body["result"]["next_action"] == "route_to_human"

    human = client.get("/requests", params={"human": 1})
    assert human.status_code == 200
    assert len(human.json()) == 1

    escalated = client.get("/requests", params={"status": "escalated"})
    assert escalated.status_code == 200
    assert len(escalated.json()) == 1

    by_category = client.get("/requests", params={"category": "price_inquiry"})
    assert by_category.status_code == 200
    assert len(by_category.json()) == 1


def test_duplicate_api(client, case_by_id) -> None:
    case = case_by_id["01_full_order"]
    payload = {
        "text": case["text"],
        "external_id": "api-ext-1",
    }
    first = client.post("/ingest", json=payload)
    second = client.post("/ingest", json=payload)
    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json()["duplicate"] is False
    assert second.json()["duplicate"] is True
    assert second.json()["request_id"] == first.json()["request_id"]
    assert len(client.get("/requests").json()) == 1


def test_filters_and_not_found(client) -> None:
    assert client.get("/requests", params={"status": "bogus"}).status_code == 422
    assert client.get("/requests", params={"category": "bogus"}).status_code == 422
    assert client.get("/requests/missing").status_code == 404
    assert client.get("/audit/missing").status_code == 404
    assert client.get("/tickets/missing").status_code == 404


def test_dashboard_human_queue_contains_complaints(client, case_by_id) -> None:
    case = case_by_id["05_complaint_full"]
    response = client.post("/ingest", json={"text": case["text"]})
    assert response.status_code == 200

    page = client.get("/", params={"human": 1})
    assert page.status_code == 200
    assert "Жалоба" in page.text
