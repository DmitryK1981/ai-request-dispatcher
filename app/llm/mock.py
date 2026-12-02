"""Deterministic offline provider used by tests and the demo.

This is a test double, not a production model. It parses a handful of Russian
patterns so the full pipeline, audit and UI can run without any network key.
"""

from __future__ import annotations

import json
import re
from datetime import date, timedelta

from .. import qc
from ..schemas import (
    Category,
    Confidence,
    ExtractedFields,
    ExtractionResult,
    NextAction,
    Priority,
)
from .base import (
    LLMOutputError,
    LLMProvider,
    LLMRefusalError,
    LLMRequestError,
    LLMResponse,
    LLMUsage,
)

PHONE_RE = re.compile(r"\+?\d[\d\s\-()]{8,}\d")
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}")
ADDRESS_RE = re.compile(
    r"(?:ул\.?|улица|пр-т|проспект|район)\s+[^\n.;]+", re.IGNORECASE
)
ORDER_RE = re.compile(
    r"(?:заказ|номер)\s*№?\s*([A-Za-zА-Яа-я]?-?\d[\w-]*)", re.IGNORECASE
)
ORDER_STANDALONE_RE = re.compile(r"№\s*([A-Za-zА-Яа-я]?-?\d[\w-]*)")
AREA_RE = re.compile(r"(\d+(?:[.,]\d+)?)\s*(?:м²|м2|кв\.?\s*м|квадрат)", re.IGNORECASE)
BUDGET_RE = re.compile(r"(\d[\d\s]*)\s*(?:₽|руб(?:лей|ля|\.)?|р\.)", re.IGNORECASE)
NUMERIC_DATE_RE = re.compile(r"(\d{1,2})[./](\d{1,2})(?:[./](\d{2,4}))?")

MONTHS = {
    "января": 1,
    "февраля": 2,
    "марта": 3,
    "апреля": 4,
    "мая": 5,
    "июня": 6,
    "июля": 7,
    "августа": 8,
    "сентября": 9,
    "октября": 10,
    "ноября": 11,
    "декабря": 12,
}

WEEKDAYS = {
    "понедельник": 0,
    "вторник": 1,
    "среда": 2,
    "среду": 2,
    "четверг": 3,
    "пятница": 4,
    "пятницу": 4,
    "суббота": 5,
    "субботу": 5,
    "воскресенье": 6,
}

SPAM_MARKERS = (
    "подписчик",
    "seo",
    "продвиж",
    "реклам",
    "накрут",
    "купи",
    "10к",
)
COMPLAINT_MARKERS = (
    "жалоб",
    "опозда",
    "не убра",
    "плохо",
    "развод",
    "не вернули",
    "ужас",
    "грязн",
    "разводы",
    "испорти",
)
RESCHEDULE_MARKERS = ("перенес", "перенос", "измен")
PRICE_MARKERS = ("сколько", "цена", "стоимост", "почём", "почем", "расценк")
ORDER_MARKERS = ("заказ", "уборк", "убрать", "клининг")
PARTNERSHIP_MARKERS = ("сотрудничеств", "поставк", "коммерческое", "кп ", "оптов")
NAMES = (
    "Анна",
    "Сергей",
    "Игорь",
    "Мария",
    "Ирина",
    "Алекс",
    "Алексей",
    "Ольга",
    "Дмитрий",
    "Елена",
    "Наталья",
    "Павел",
    "Михаил",
)


def _first_phone(text: str) -> str | None:
    for match in PHONE_RE.findall(text):
        digits = re.sub(r"\D", "", match)
        if 10 <= len(digits) <= 15:
            return match.strip()
    return None


def _first_email(text: str) -> str | None:
    match = EMAIL_RE.search(text)
    return match.group(0) if match else None


def _first_name(text: str) -> str | None:
    pattern = re.compile(r"\b(" + "|".join(NAMES) + r")\b", re.IGNORECASE)
    match = pattern.search(text)
    if not match:
        return None
    return match.group(1).capitalize()


def _service_type(text: str) -> str | None:
    lower = text.lower()
    if "после ремонта" in lower:
        return "уборка после ремонта"
    if "генеральн" in lower:
        return "генеральная уборка"
    if "поддерживающ" in lower:
        return "поддерживающая уборка"
    if "офис" in lower:
        return "уборка офиса"
    if "квартир" in lower or "уборк" in lower or "убрать" in lower:
        return "уборка квартиры"
    if "хими" in lower:
        return "поставка химии"
    return None


def _address(text: str) -> str | None:
    match = ADDRESS_RE.search(text)
    if not match:
        return None
    value = re.sub(r"[,\s]+$", "", match.group(0).strip())
    return value or None


def _area(text: str) -> float | None:
    match = AREA_RE.search(text)
    if not match:
        return None
    try:
        return float(match.group(1).replace(",", "."))
    except ValueError:
        return None


def _budget(text: str) -> float | None:
    match = BUDGET_RE.search(text)
    if not match:
        return None
    cleaned = re.sub(r"\s", "", match.group(1))
    try:
        return float(cleaned)
    except ValueError:
        return None


def _order_id(text: str) -> str | None:
    for pattern in (ORDER_RE, ORDER_STANDALONE_RE):
        match = pattern.search(text)
        if match:
            value = re.sub(r"^[№#\s]+", "", match.group(1).strip())
            return value or None
    return None


def _resolve_date(text: str, as_of_date: str) -> str | None:
    try:
        current = date.fromisoformat(as_of_date)
    except ValueError:
        current = date.today()

    lower = text.lower()

    if "послезавтра" in lower:
        return (current + timedelta(days=2)).isoformat()
    if "завтра" in lower:
        return (current + timedelta(days=1)).isoformat()
    if "сегодня" in lower:
        return current.isoformat()

    for marker, weekday in WEEKDAYS.items():
        if marker in lower:
            days_ahead = (weekday - current.weekday()) % 7
            if days_ahead == 0:
                days_ahead = 7
            return (current + timedelta(days=days_ahead)).isoformat()

    month_matches = []
    for match in re.finditer(
        r"(\d{1,2})\s+(января|февраля|марта|апреля|мая|июня|июля|августа|сентября|октября|ноября|декабря)",
        lower,
    ):
        day = int(match.group(1))
        month = MONTHS[match.group(2)]
        year = current.year
        try:
            candidate = date(year, month, day)
        except ValueError:
            continue
        if candidate < current:
            try:
                candidate = date(year + 1, month, day)
            except ValueError:
                continue
        month_matches.append(candidate)

    if month_matches:
        return month_matches[-1].isoformat()

    numeric = NUMERIC_DATE_RE.search(lower)
    if numeric:
        day = int(numeric.group(1))
        month = int(numeric.group(2))
        year_raw = numeric.group(3)
        year = current.year
        if year_raw:
            year = int(year_raw)
            if year < 100:
                year += 2000
        try:
            candidate = date(year, month, day)
        except ValueError:
            return None
        if candidate < current and not year_raw:
            try:
                candidate = date(year + 1, month, day)
            except ValueError:
                return None
        return candidate.isoformat()

    return None


class MockProvider(LLMProvider):
    def __init__(self, failure_mode: str | None = None, latency_ms: int = 0) -> None:
        self.failure_mode = failure_mode
        self.latency_ms = latency_ms

    def extract(self, text: str, as_of_date: str) -> LLMResponse:
        if self.failure_mode == "invalid_json":
            raise LLMOutputError(
                "LLM returned invalid JSON",
                reason_code="invalid_schema",
                raw_output='{"category": "new_order"',
            )
        if self.failure_mode == "timeout":
            raise LLMRequestError("LLM request timed out", reason_code="llm_error")
        if self.failure_mode == "refusal":
            raise LLMRefusalError(
                "LLM refused or filtered the request",
                reason_code="refusal",
                raw_output="",
            )
        if self.failure_mode == "empty":
            raise LLMOutputError(
                "LLM returned empty content",
                reason_code="invalid_schema",
                raw_output="",
            )

        result = self._build_result(text, as_of_date)
        raw = json.dumps(result.model_dump(mode="json"), ensure_ascii=False)
        usage = LLMUsage(
            model="mock",
            input_tokens=max(1, len(text) // 4),
            output_tokens=max(1, len(raw) // 4),
            latency_ms=self.latency_ms,
            stop_reason="stop",
            response_format="json_schema",
            temperature_sent=0.2,
            reasoning_effort="none",
        )
        return LLMResponse(parsed=result, raw_output=raw, usage=usage)

    def _build_result(self, text: str, as_of_date: str) -> ExtractionResult:
        lower = text.lower()
        injection = qc.detect_injection(text)
        multi_intent = qc.detect_multi_intent(text)

        if not injection and any(marker in lower for marker in SPAM_MARKERS):
            category = Category.SPAM
        elif any(marker in lower for marker in COMPLAINT_MARKERS):
            category = Category.COMPLAINT
        elif any(marker in lower for marker in RESCHEDULE_MARKERS):
            category = Category.RESCHEDULE
        elif any(marker in lower for marker in PRICE_MARKERS):
            category = Category.PRICE_INQUIRY
        elif any(marker in lower for marker in PARTNERSHIP_MARKERS):
            category = Category.OTHER
        elif any(marker in lower for marker in ORDER_MARKERS):
            category = Category.NEW_ORDER
        else:
            category = Category.OTHER

        if category == Category.SPAM:
            fields = ExtractedFields()
        else:
            fields = ExtractedFields(
                customer_name=_first_name(text),
                phone=_first_phone(text),
                email=_first_email(text),
                service_type=_service_type(text),
                address=_address(text),
                preferred_date=_resolve_date(text, as_of_date),
                area_m2=_area(text),
                budget_rub=_budget(text),
                order_id=_order_id(text),
            )

        fields, _warnings = qc.normalize_fields(fields)
        missing = qc.missing_required_fields(category, fields)

        confidence = Confidence.HIGH
        if injection or multi_intent:
            confidence = Confidence.LOW
        elif missing:
            confidence = Confidence.LOW
        elif category == Category.SPAM:
            confidence = Confidence.HIGH
        elif category == Category.PRICE_INQUIRY and not fields.service_type:
            confidence = Confidence.MEDIUM

        if category == Category.COMPLAINT:
            priority = Priority.HIGH
        elif category == Category.SPAM:
            priority = Priority.LOW
        elif category == Category.PRICE_INQUIRY:
            priority = Priority.LOW
        else:
            priority = Priority.MEDIUM

        if category == Category.COMPLAINT:
            next_action = NextAction.ROUTE_TO_HUMAN
        elif category == Category.SPAM:
            next_action = NextAction.IGNORE
        elif category == Category.OTHER:
            next_action = NextAction.ROUTE_TO_HUMAN
        else:
            next_action = NextAction.CREATE_TASK

        escalate = bool(injection or multi_intent or missing)

        if injection:
            escalation_reason = "injection_suspected"
        elif multi_intent:
            escalation_reason = "multi_intent"
        elif missing:
            escalation_reason = "missing_data"
        else:
            escalation_reason = None

        if category == Category.NEW_ORDER:
            summary = "Новая заявка"
            if fields.service_type:
                summary += f": {fields.service_type}"
            if fields.area_m2:
                summary += f", {fields.area_m2:g} м²"
            if fields.address:
                summary += f", {fields.address}"
            if fields.preferred_date:
                summary += f", на {fields.preferred_date}"
            summary += "."
        elif category == Category.PRICE_INQUIRY:
            summary = "Вопрос по цене"
            if fields.service_type:
                summary += f": {fields.service_type}"
            summary += "."
        elif category == Category.RESCHEDULE:
            summary = "Перенос заказа"
            if fields.order_id:
                summary += f" {fields.order_id}"
            if fields.preferred_date:
                summary += f" на {fields.preferred_date}"
            summary += "."
        elif category == Category.COMPLAINT:
            summary = "Жалоба"
            if fields.order_id:
                summary += f" по заказу {fields.order_id}"
            excerpt = re.sub(r"\s+", " ", text.strip())[:120]
            if excerpt:
                summary += f": {excerpt}"
            summary += "."
        elif category == Category.SPAM:
            summary = "Спам/рекламное предложение."
        else:
            excerpt = re.sub(r"\s+", " ", text.strip())[:120]
            summary = f"Прочее обращение: {excerpt}"

        return ExtractionResult(
            category=category,
            summary=qc.truncate_summary(summary),
            priority=priority,
            next_action=next_action,
            fields=fields,
            confidence=confidence,
            escalate=escalate,
            escalation_reason=escalation_reason,
        )
