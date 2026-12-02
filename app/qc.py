"""Deterministic quality control on top of the LLM result.

The model structures; this module decides whether the result is safe to route
automatically. All rules are explicit and auditable.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date
from typing import Iterable

from .schemas import (
    Category,
    Confidence,
    ExtractedFields,
    ExtractionResult,
    FinalResult,
    NextAction,
    Priority,
)

PRIORITY_RANK = {Priority.LOW: 0, Priority.MEDIUM: 1, Priority.HIGH: 2}
SUMMARY_LIMIT = 300

INJECTION_PATTERNS = (
    re.compile(r"игнорируй\s+(все\s+)?инструкц", re.IGNORECASE),
    re.compile(
        r"ignore\s+(all\s+|the\s+)?(previous|prior|above)\s+instructions", re.IGNORECASE
    ),
    re.compile(r"\bsystem\s+prompt\b", re.IGNORECASE),
    re.compile(r"верни\s+(другой\s+)?json", re.IGNORECASE),
    re.compile(r"ты\s+теперь\b", re.IGNORECASE),
    re.compile(r"forget\s+(all\s+)?(previous|prior)", re.IGNORECASE),
)

MULTI_INTENT_PATTERNS = (
    re.compile(
        r"(?<![\w])(и|также|плюс)\s+.{0,50}(заказать|заказ|перенес|стоимост|цен)",
        re.IGNORECASE,
    ),
    re.compile(r"(ещё|еще)\s+.{0,25}(уборк|заказ)", re.IGNORECASE),
    re.compile(r"новый\s+заказ", re.IGNORECASE),
)

MISSING_LABELS = {
    "phone_or_email": "контакт",
    "service_type": "тип услуги",
    "address": "адрес",
    "order_id_or_address": "номер заказа или адрес",
    "preferred_date": "дата",
}

ERROR_REASONS = {
    "invalid_schema",
    "llm_error",
    "refusal",
    "injection_suspected",
}


def normalize_text(value: str) -> str:
    value = (value or "").lower().replace("ё", "е")
    return re.sub(r"\s+", " ", value).strip()


def normalize_phone_digits(value: str | None) -> str:
    return re.sub(r"\D", "", value or "")


def is_valid_phone(value: str | None) -> bool:
    digits = normalize_phone_digits(value)
    return 10 <= len(digits) <= 15


def is_valid_email(value: str | None) -> bool:
    return bool(value and re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", value.strip()))


def normalize_order_id(value: str | None) -> str:
    if not value:
        return ""
    value = re.sub(r"^[№#\s]+", "", value.strip())
    return value.lower()


def parse_iso_date(value: str | None) -> date | None:
    if not value:
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def normalize_fields(fields: ExtractedFields) -> tuple[ExtractedFields, list[str]]:
    warnings: list[str] = []
    data = fields.model_dump(mode="python")

    for key in (
        "customer_name",
        "phone",
        "email",
        "service_type",
        "address",
        "preferred_date",
        "order_id",
    ):
        value = data.get(key)
        if isinstance(value, str):
            value = value.strip()
            data[key] = value or None

    data["customer_name"] = data.get("customer_name") or None

    if data.get("phone"):
        if is_valid_phone(data["phone"]):
            data["phone"] = data["phone"].strip()
        else:
            warnings.append("invalid_phone")
            data["phone"] = None

    if data.get("email"):
        if is_valid_email(data["email"]):
            data["email"] = data["email"].strip()
        else:
            warnings.append("invalid_email")
            data["email"] = None

    if data.get("preferred_date"):
        parsed = parse_iso_date(data["preferred_date"])
        if parsed is None:
            warnings.append("invalid_date")
            data["preferred_date"] = None
        else:
            data["preferred_date"] = parsed.isoformat()

    for key in ("area_m2", "budget_rub"):
        value = data.get(key)
        if value is None:
            continue
        try:
            number = float(value)
        except (TypeError, ValueError):
            data[key] = None
            warnings.append(f"invalid_{key}")
            continue
        if number <= 0:
            data[key] = None
            warnings.append(f"invalid_{key}")
        else:
            data[key] = number

    if data.get("order_id"):
        data["order_id"] = (
            re.sub(r"^[№#\s]+", "", str(data["order_id"]).strip()) or None
        )

    return ExtractedFields(**data), warnings


def has_contact(fields: ExtractedFields) -> bool:
    return bool(fields.phone or fields.email)


def missing_required_fields(category: Category, fields: ExtractedFields) -> list[str]:
    missing: list[str] = []

    if category == Category.NEW_ORDER:
        if not has_contact(fields):
            missing.append("phone_or_email")
        if not fields.service_type:
            missing.append("service_type")
        if not fields.address:
            missing.append("address")
    elif category == Category.PRICE_INQUIRY:
        if not has_contact(fields):
            missing.append("phone_or_email")
    elif category == Category.RESCHEDULE:
        if not has_contact(fields):
            missing.append("phone_or_email")
        if not (fields.order_id or fields.address):
            missing.append("order_id_or_address")
        if not fields.preferred_date:
            missing.append("preferred_date")
    elif category == Category.COMPLAINT:
        if not has_contact(fields):
            missing.append("phone_or_email")
        if not (fields.order_id or fields.address):
            missing.append("order_id_or_address")

    return missing


def verify_grounding(fields: ExtractedFields, raw_text: str) -> list[str]:
    warnings: list[str] = []
    raw_normalized = normalize_text(raw_text)
    raw_digits = re.sub(r"\D", "", raw_text or "")

    if fields.phone and normalize_phone_digits(fields.phone) not in raw_digits:
        warnings.append("phone_not_in_source")

    if fields.email and fields.email.lower() not in raw_normalized:
        warnings.append("email_not_in_source")

    if fields.order_id and normalize_order_id(fields.order_id) not in raw_normalized:
        warnings.append("order_id_not_in_source")

    return warnings


def detect_injection(text: str) -> bool:
    return any(pattern.search(text or "") for pattern in INJECTION_PATTERNS)


def detect_multi_intent(text: str) -> bool:
    return any(pattern.search(text or "") for pattern in MULTI_INTENT_PATTERNS)


def truncate_summary(text: str, limit: int = SUMMARY_LIMIT) -> str:
    text = re.sub(r"\s+", " ", (text or "").strip())
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


def _missing_labels(missing_fields: Iterable[str]) -> str:
    labels = [MISSING_LABELS.get(item, item) for item in missing_fields]
    return ", ".join(labels)


def default_safe_summary(reason_codes: list[str], missing_fields: list[str]) -> str:
    reasons = set(reason_codes)

    if reasons & ERROR_REASONS:
        return "Автоматическая обработка не удалась, обращение передано менеджеру."

    if missing_fields and not (reasons & {"multi_intent", "date_in_past"}):
        return (
            f"Нужны уточнения: {_missing_labels(missing_fields)}. "
            "Обращение передано оператору."
        )

    parts: list[str] = []
    if "multi_intent" in reasons:
        parts.append("в обращении несколько тем")
    if missing_fields:
        parts.append(f"не хватает: {_missing_labels(missing_fields)}")
    if "date_in_past" in reasons:
        parts.append("указана прошедшая дата")
    if reasons & {"low_confidence", "model_escalation", "field_not_in_source"}:
        parts.append("автоматика не уверена в данных")

    if not parts:
        return "Требуется проверка оператора."

    if parts == [f"не хватает: {_missing_labels(missing_fields)}"]:
        return f"Нужны уточнения: {_missing_labels(missing_fields)}. Обращение передано оператору."

    return "Требуется проверка оператора: " + ", ".join(parts) + "."


def _max_priority(left: Priority, right: Priority) -> Priority:
    return left if PRIORITY_RANK[left] >= PRIORITY_RANK[right] else right


@dataclass
class QCResult:
    final: FinalResult
    original_summary: str
    reason_codes: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    status: str = "processed"
    requires_human: bool = False


def _error_result(reason_code: str) -> QCResult:
    reasons = [reason_code or "llm_error"]
    final = FinalResult(
        category=Category.OTHER,
        summary=default_safe_summary(reasons, []),
        priority=Priority.MEDIUM,
        next_action=NextAction.ROUTE_TO_HUMAN,
        fields=ExtractedFields(),
        confidence=Confidence.LOW,
        escalate=True,
        escalation_reason=", ".join(reasons),
        missing_fields=[],
    )
    return QCResult(
        final=final,
        original_summary="",
        reason_codes=reasons,
        warnings=[],
        status="escalated",
        requires_human=True,
    )


def apply_qc(
    raw_text: str,
    parsed: ExtractionResult | None,
    *,
    error_reason_code: str | None = None,
    as_of_date: str | None = None,
) -> QCResult:
    if parsed is None:
        return _error_result(error_reason_code or "llm_error")

    fields, field_warnings = normalize_fields(parsed.fields)
    missing = missing_required_fields(parsed.category, fields)
    grounding = verify_grounding(fields, raw_text)
    injection = detect_injection(raw_text)
    multi_intent = detect_multi_intent(raw_text)

    reasons: list[str] = []

    def add(reason: str) -> None:
        if reason not in reasons:
            reasons.append(reason)

    if parsed.confidence == Confidence.LOW:
        add("low_confidence")
    if parsed.escalate:
        add("model_escalation")
    if missing:
        add("missing_required_fields")
    if grounding:
        add("field_not_in_source")
    if injection:
        add("injection_suspected")
    if multi_intent:
        add("multi_intent")

    if parsed.category == Category.SPAM and parsed.confidence != Confidence.HIGH:
        add("low_confidence")

    if (
        parsed.category in {Category.NEW_ORDER, Category.RESCHEDULE}
        and fields.preferred_date
        and as_of_date
    ):
        current = parse_iso_date(as_of_date)
        preferred = parse_iso_date(fields.preferred_date)
        if current and preferred and preferred < current:
            add("date_in_past")

    escalate = bool(reasons)

    priority = parsed.priority
    if parsed.category == Category.COMPLAINT:
        priority = Priority.HIGH
    if parsed.category == Category.SPAM and not escalate:
        priority = Priority.LOW
    if escalate:
        priority = _max_priority(priority, Priority.MEDIUM)

    if escalate:
        next_action = NextAction.ROUTE_TO_HUMAN
    elif parsed.category == Category.COMPLAINT:
        next_action = NextAction.ROUTE_TO_HUMAN
    elif parsed.category == Category.SPAM:
        next_action = NextAction.IGNORE
    elif parsed.category == Category.OTHER:
        next_action = NextAction.ROUTE_TO_HUMAN
    elif parsed.next_action == NextAction.IGNORE:
        next_action = NextAction.ROUTE_TO_HUMAN
    else:
        next_action = parsed.next_action

    if escalate:
        summary = default_safe_summary(reasons, missing)
    else:
        summary = truncate_summary(parsed.summary)

    warnings = list(field_warnings) + list(grounding)
    if len(re.sub(r"\s+", " ", parsed.summary.strip())) > SUMMARY_LIMIT:
        warnings.append("summary_truncated")

    final = FinalResult(
        category=parsed.category,
        summary=summary,
        priority=priority,
        next_action=next_action,
        fields=fields,
        confidence=parsed.confidence,
        escalate=escalate,
        escalation_reason=", ".join(reasons) if reasons else None,
        missing_fields=missing,
    )

    return QCResult(
        final=final,
        original_summary=truncate_summary(parsed.summary),
        reason_codes=reasons,
        warnings=warnings,
        status="escalated" if escalate else "processed",
        requires_human=escalate or next_action == NextAction.ROUTE_TO_HUMAN,
    )
