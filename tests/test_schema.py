from __future__ import annotations

import pytest
from pydantic import ValidationError

from app.llm.mock import MockProvider
from app.schemas import (
    ExtractionResult,
    IngestRequest,
    strict_schema,
)

VALID_PAYLOAD = {
    "category": "new_order",
    "summary": "Клиент просит генеральную уборку.",
    "priority": "medium",
    "next_action": "create_task",
    "fields": {
        "customer_name": "Анна",
        "phone": "+7 999 123-45-67",
        "email": None,
        "service_type": "генеральная уборка",
        "address": "ул. Ленина, 10",
        "preferred_date": "2026-12-05",
        "area_m2": 65,
        "budget_rub": None,
        "order_id": None,
    },
    "confidence": "high",
    "escalate": False,
    "escalation_reason": None,
}


def test_valid_extraction_result() -> None:
    result = ExtractionResult.model_validate(VALID_PAYLOAD)
    assert result.category.value == "new_order"
    assert result.fields.area_m2 == 65.0


def test_extra_field_is_rejected() -> None:
    payload = dict(VALID_PAYLOAD)
    payload["unexpected"] = "must fail"
    with pytest.raises(ValidationError):
        ExtractionResult.model_validate(payload)


def test_invalid_enum_is_rejected() -> None:
    payload = dict(VALID_PAYLOAD)
    payload["category"] = "unknown_category"
    with pytest.raises(ValidationError):
        ExtractionResult.model_validate(payload)


def test_blank_text_is_rejected() -> None:
    with pytest.raises(ValidationError):
        IngestRequest(text="   ")


def test_source_is_website_only() -> None:
    with pytest.raises(ValidationError):
        IngestRequest(text="Нужна уборка", source="email")  # type: ignore[arg-type]


def test_external_id_blank_becomes_none() -> None:
    request = IngestRequest(text="Нужна уборка", external_id="   ")
    assert request.external_id is None


def test_strict_schema_is_self_contained_and_closed() -> None:
    schema = strict_schema()
    assert schema["additionalProperties"] is False
    assert set(schema["required"]) == set(schema["properties"])
    assert "$defs" not in schema

    fields = schema["properties"]["fields"]
    assert fields["additionalProperties"] is False
    assert set(fields["required"]) == set(fields["properties"])
    for field_schema in fields["properties"].values():
        assert "null" in field_schema["type"]

    assert "null" in schema["properties"]["escalation_reason"]["type"]


def test_strict_schema_is_a_copy() -> None:
    first = strict_schema()
    first["properties"]["summary"]["type"] = "number"
    second = strict_schema()
    assert second["properties"]["summary"]["type"] == "string"


def test_mock_provider_returns_valid_result() -> None:
    response = MockProvider().extract(
        "Нужна генеральная уборка 60 м² 5 декабря, ул. Ленина, 10. "
        "Анна, +7 999 123-45-67.",
        "2026-11-30",
    )
    assert isinstance(response.parsed, ExtractionResult)
    assert response.parsed.category.value == "new_order"
    assert response.usage.model == "mock"
    assert response.raw_output
