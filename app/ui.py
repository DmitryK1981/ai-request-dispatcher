"""Russian labels and Jinja filters for the dashboard and task workflow."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any

CATEGORY_LABELS = {
    "new_order": "Новая заявка",
    "price_inquiry": "Вопрос по цене",
    "reschedule": "Перенос",
    "complaint": "Жалоба",
    "spam": "Спам",
    "other": "Прочее",
}

PRIORITY_LABELS = {
    "low": "Низкий",
    "medium": "Средний",
    "high": "Высокий",
}

STATUS_LABELS = {
    "processed": "Обработано",
    "escalated": "Эскалировано",
    "success": "Успех",
    "schema_error": "Ошибка схемы",
    "llm_error": "Ошибка LLM",
    "duplicate": "Дубликат",
}

NEXT_ACTION_LABELS = {
    "create_task": "Создать задачу",
    "request_clarification": "Уточнить данные",
    "route_to_human": "Передать человеку",
    "ignore": "Игнорировать",
}

CONFIDENCE_LABELS = {
    "high": "Высокая",
    "medium": "Средняя",
    "low": "Низкая",
}

TASK_STATUS_LABELS = {
    "open": "Открыта",
    "closed": "Закрыта",
}

TASK_EVENT_LABELS = {
    "created": "Создана",
    "assigned": "Назначена",
    "closed": "Закрыта",
    "reopened": "Открыта заново",
}

FIELD_LABELS = {
    "customer_name": "Клиент",
    "phone": "Телефон",
    "email": "Email",
    "service_type": "Услуга",
    "address": "Адрес",
    "preferred_date": "Дата",
    "area_m2": "Площадь, м²",
    "budget_rub": "Бюджет, ₽",
    "order_id": "Заказ",
}


def _label(mapping: dict[str, str], value: Any) -> str:
    if value is None:
        return "—"
    key = str(value)
    return mapping.get(key, key)


def category_label(value: Any) -> str:
    return _label(CATEGORY_LABELS, value)


def priority_label(value: Any) -> str:
    return _label(PRIORITY_LABELS, value)


def status_label(value: Any) -> str:
    return _label(STATUS_LABELS, value)


def next_action_label(value: Any) -> str:
    return _label(NEXT_ACTION_LABELS, value)


def confidence_label(value: Any) -> str:
    return _label(CONFIDENCE_LABELS, value)


def task_status_label(value: Any) -> str:
    return _label(TASK_STATUS_LABELS, value)


def task_event_label(value: Any) -> str:
    return _label(TASK_EVENT_LABELS, value)


def fmt_dt(value: Any) -> str:
    if not value:
        return "—"
    try:
        parsed = datetime.fromisoformat(str(value))
    except ValueError:
        return str(value)
    return parsed.strftime("%d.%m.%Y %H:%M")


def pretty_json(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        try:
            value = json.loads(value)
        except (TypeError, ValueError):
            return value
    try:
        return json.dumps(value, ensure_ascii=False, indent=2)
    except (TypeError, ValueError):
        return str(value)


def shorten(value: Any, limit: int = 120) -> str:
    text = str(value or "").strip()
    if len(text) <= limit:
        return text
    return text[: limit - 1].rstrip() + "…"


def field_items(fields: Any) -> list[tuple[str, Any]]:
    if not isinstance(fields, dict):
        return []
    items: list[tuple[str, Any]] = []
    for key, label in FIELD_LABELS.items():
        value = fields.get(key)
        if value not in (None, "", []):
            items.append((label, value))
    for key, value in fields.items():
        if key not in FIELD_LABELS and value not in (None, "", []):
            items.append((key, value))
    return items


def register_filters(env: Any) -> None:
    env.filters.update(
        {
            "category_label": category_label,
            "priority_label": priority_label,
            "status_label": status_label,
            "next_action_label": next_action_label,
            "confidence_label": confidence_label,
            "task_status_label": task_status_label,
            "task_event_label": task_event_label,
            "fmt_dt": fmt_dt,
            "pretty_json": pretty_json,
            "shorten": shorten,
        }
    )
    env.globals.update(
        {
            "category_label": category_label,
            "priority_label": priority_label,
            "status_label": status_label,
            "next_action_label": next_action_label,
            "confidence_label": confidence_label,
            "task_status_label": task_status_label,
            "task_event_label": task_event_label,
            "field_items": field_items,
        }
    )
