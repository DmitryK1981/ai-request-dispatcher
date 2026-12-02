"""Pydantic contracts and the strict JSON Schema sent to the LLM."""

from __future__ import annotations

import copy
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator


class Category(str, Enum):
    NEW_ORDER = "new_order"
    PRICE_INQUIRY = "price_inquiry"
    RESCHEDULE = "reschedule"
    COMPLAINT = "complaint"
    SPAM = "spam"
    OTHER = "other"


class Priority(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"


class NextAction(str, Enum):
    CREATE_TASK = "create_task"
    REQUEST_CLARIFICATION = "request_clarification"
    ROUTE_TO_HUMAN = "route_to_human"
    IGNORE = "ignore"


class Confidence(str, Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class ExtractedFields(BaseModel):
    model_config = ConfigDict(extra="forbid")

    customer_name: str | None = None
    phone: str | None = None
    email: str | None = None
    service_type: str | None = None
    address: str | None = None
    preferred_date: str | None = None
    area_m2: float | None = None
    budget_rub: float | None = None
    order_id: str | None = None

    @field_validator(
        "customer_name",
        "phone",
        "email",
        "service_type",
        "address",
        "preferred_date",
        "order_id",
        mode="before",
    )
    @classmethod
    def _strip_strings(cls, value: Any) -> Any:
        if isinstance(value, str):
            value = value.strip()
            return value or None
        return value

    @field_validator("area_m2", "budget_rub", mode="before")
    @classmethod
    def _positive_numbers(cls, value: Any) -> Any:
        if value is None or value == "":
            return None
        if isinstance(value, bool):
            return None
        if isinstance(value, str):
            cleaned = value.replace(",", ".").replace(" ", "").strip()
            if not cleaned:
                return None
            try:
                value = float(cleaned)
            except ValueError:
                return None
        if isinstance(value, (int, float)) and value <= 0:
            return None
        return value


class ExtractionResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    category: Category
    summary: str = Field(min_length=1, max_length=500)
    priority: Priority
    next_action: NextAction
    fields: ExtractedFields
    confidence: Confidence
    escalate: bool
    escalation_reason: str | None = None

    @field_validator("summary")
    @classmethod
    def _summary_not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("summary must not be empty")
        return value


class FinalResult(BaseModel):
    """Result after deterministic QC, safe to return to the caller."""

    model_config = ConfigDict(extra="forbid")

    category: Category
    summary: str
    priority: Priority
    next_action: NextAction
    fields: ExtractedFields
    confidence: Confidence
    escalate: bool
    escalation_reason: str | None = None
    missing_fields: list[str] = Field(default_factory=list)


class IngestRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    text: str = Field(min_length=1, max_length=10000)
    source: Literal["website"] = "website"
    external_id: str | None = Field(default=None, max_length=100)

    @field_validator("text")
    @classmethod
    def _text_not_blank(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("text must not be empty")
        return value

    @field_validator("external_id", mode="before")
    @classmethod
    def _external_id_clean(cls, value: Any) -> Any:
        if isinstance(value, str):
            value = value.strip()
            return value or None
        return value


class TaskInfo(BaseModel):
    id: str
    title: str
    status: str


class IngestResponse(BaseModel):
    request_id: str
    status: str
    result: FinalResult
    task: TaskInfo | None = None
    audit_id: str
    duplicate: bool = False


CATEGORY_VALUES = [item.value for item in Category]
PRIORITY_VALUES = [item.value for item in Priority]
NEXT_ACTION_VALUES = [item.value for item in NextAction]
CONFIDENCE_VALUES = [item.value for item in Confidence]

_FIELD_PROPERTIES: dict[str, Any] = {
    "customer_name": {"type": ["string", "null"]},
    "phone": {"type": ["string", "null"]},
    "email": {"type": ["string", "null"]},
    "service_type": {"type": ["string", "null"]},
    "address": {"type": ["string", "null"]},
    "preferred_date": {"type": ["string", "null"]},
    "area_m2": {"type": ["number", "null"]},
    "budget_rub": {"type": ["number", "null"]},
    "order_id": {"type": ["string", "null"]},
}

# Strict mode requires every property in "required", no optional objects, and
# additionalProperties=false. Nullable values are represented as union types.
EXTRACTION_JSON_SCHEMA: dict[str, Any] = {
    "type": "object",
    "additionalProperties": False,
    "required": [
        "category",
        "summary",
        "priority",
        "next_action",
        "fields",
        "confidence",
        "escalate",
        "escalation_reason",
    ],
    "properties": {
        "category": {"type": "string", "enum": CATEGORY_VALUES},
        "summary": {"type": "string"},
        "priority": {"type": "string", "enum": PRIORITY_VALUES},
        "next_action": {"type": "string", "enum": NEXT_ACTION_VALUES},
        "fields": {
            "type": "object",
            "additionalProperties": False,
            "required": list(_FIELD_PROPERTIES.keys()),
            "properties": _FIELD_PROPERTIES,
        },
        "confidence": {"type": "string", "enum": CONFIDENCE_VALUES},
        "escalate": {"type": "boolean"},
        "escalation_reason": {"type": ["string", "null"]},
    },
}


def strict_schema() -> dict[str, Any]:
    """Return a fresh copy so callers cannot mutate the module-level schema."""
    return copy.deepcopy(EXTRACTION_JSON_SCHEMA)
