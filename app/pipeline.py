"""The end-to-end process: input -> LLM -> validation/QC -> persistence -> audit."""

from __future__ import annotations

import json
import logging
import sqlite3
import uuid
from typing import Any

from . import qc
from .actions import (
    find_ticket_by_external_id,
    get_task_for_ticket,
    insert_audit,
    insert_task,
    insert_task_event,
    insert_ticket,
    insert_webhook_outbox,
)
from .config import Settings
from .db import get_connection, init_db
from .llm.base import LLMError, LLMProvider, LLMRequestError, LLMUsage
from .schemas import Category, FinalResult, NextAction
from .timeutil import now_moscow
from .ui import CATEGORY_LABELS
from .webhook import build_outbox_row, deliver_outbox

logger = logging.getLogger(__name__)


class InputValidationError(ValueError):
    """Invalid request text/source, rejected before any LLM call."""


def _id(prefix: str) -> str:
    return prefix + uuid.uuid4().hex[:16]


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False)


def _clip(value: str, limit: int = 90) -> str:
    text = " ".join((value or "").split())
    return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def _normalize_input(settings: Settings, text: str | None) -> str:
    normalized = (text or "").strip()
    if not normalized:
        raise InputValidationError("text must not be empty")
    if len(normalized) > settings.max_input_chars:
        raise InputValidationError(
            f"text is too long (max {settings.max_input_chars} characters)"
        )
    return normalized


def _normalize_source(source: str | None) -> str:
    value = (source or "website").strip().lower()
    if value != "website":
        raise InputValidationError("source must be 'website' in this MVP")
    return value


def _normalize_external_id(external_id: str | None) -> str | None:
    value = (external_id or "").strip()
    if not value:
        return None
    if len(value) > 100:
        raise InputValidationError("external_id must be at most 100 characters")
    return value


def _final_from_ticket(ticket: dict[str, Any]) -> dict[str, Any]:
    return {
        "category": ticket["category"],
        "summary": ticket["summary"],
        "priority": ticket["priority"],
        "next_action": ticket["next_action"],
        "fields": ticket["fields"],
        "confidence": ticket["confidence"],
        "escalate": ticket["escalate"],
        "escalation_reason": ticket["escalation_reason"],
        "missing_fields": ticket["missing_fields"],
    }


def _task_info(task: dict[str, Any] | None) -> dict[str, str] | None:
    if task is None:
        return None
    return {"id": task["id"], "title": task["title"], "status": task["status"]}


def _task_payload(
    final: FinalResult,
    *,
    request_id: str,
    ticket_id: str,
    created_at: str,
) -> dict[str, Any] | None:
    if final.next_action == NextAction.IGNORE:
        return None

    category_label = CATEGORY_LABELS.get(final.category.value, final.category.value)

    if final.escalate:
        title = f"Проверить обращение: {category_label}"
    elif final.next_action == NextAction.REQUEST_CLARIFICATION:
        title = f"Уточнить данные: {_clip(final.summary)}"
    elif final.category == Category.COMPLAINT:
        title = f"Жалоба: {_clip(final.summary)}"
    elif final.category == Category.NEW_ORDER:
        title = f"Новая заявка: {_clip(final.summary)}"
    elif final.category == Category.PRICE_INQUIRY:
        title = "Ответить на вопрос по цене"
    elif final.category == Category.RESCHEDULE:
        title = f"Перенести заказ: {_clip(final.summary)}"
    else:
        title = f"Разобрать обращение: {_clip(final.summary)}"

    description_lines = [final.summary]
    if final.missing_fields:
        description_lines.append("Не хватает: " + ", ".join(final.missing_fields))
    if final.escalation_reason:
        description_lines.append("Причина: " + final.escalation_reason)
    description_lines.append("request_id: " + request_id)
    field_data = final.fields.model_dump(mode="json", exclude_none=True)
    if field_data:
        description_lines.append("Поля: " + _json(field_data))

    return {
        "id": _id("task_"),
        "ticket_id": ticket_id,
        "title": title,
        "description": "\n".join(description_lines),
        "priority": final.priority.value,
        "assigned_to": "manager",
        "status": "open",
        "created_at": created_at,
        "updated_at": created_at,
        "closed_at": None,
        "closed_by": None,
    }


def _ticket_payload(
    final: FinalResult,
    qc_result: qc.QCResult,
    *,
    request_id: str,
    external_id: str | None,
    source: str,
    ticket_id: str,
    created_at: str,
) -> dict[str, Any]:
    return {
        "id": ticket_id,
        "request_id": request_id,
        "external_id": external_id,
        "source": source,
        "category": final.category.value,
        "summary": final.summary,
        "original_summary": qc_result.original_summary or final.summary,
        "priority": final.priority.value,
        "next_action": final.next_action.value,
        "fields_json": _json(final.fields.model_dump(mode="json")),
        "confidence": final.confidence.value,
        "escalate": 1 if final.escalate else 0,
        "escalation_reason": final.escalation_reason,
        "missing_fields_json": _json(final.missing_fields),
        "status": qc_result.status,
        "created_at": created_at,
    }


def _audit_status(llm_error: LLMError | None, qc_result: qc.QCResult) -> str:
    if llm_error is not None:
        return (
            "schema_error" if llm_error.reason_code == "invalid_schema" else "llm_error"
        )
    return "escalated" if qc_result.status == "escalated" else "success"


def _usage_values(
    settings: Settings,
    usage: LLMUsage | None,
    llm_error: LLMError | None,
) -> dict[str, Any]:
    if usage is not None:
        return {
            "model": usage.model,
            "response_format": usage.response_format or settings.llm_response_format,
            "temperature_sent": usage.temperature_sent,
            "reasoning_effort": usage.reasoning_effort,
            "stop_reason": usage.stop_reason,
            "latency_ms": usage.latency_ms,
            "input_tokens": usage.input_tokens,
            "output_tokens": usage.output_tokens,
        }
    return {
        "model": settings.llm_model,
        "response_format": settings.llm_response_format,
        "temperature_sent": settings.llm_temperature,
        "reasoning_effort": settings.llm_reasoning_effort,
        "stop_reason": llm_error.stop_reason if llm_error else None,
        "latency_ms": 0,
        "input_tokens": 0,
        "output_tokens": 0,
    }


def _audit_payload(
    *,
    audit_id: str,
    request_id: str,
    received_at: str,
    source: str,
    raw_text: str,
    status: str,
    settings: Settings,
    as_of_date: str,
    usage: LLMUsage | None,
    llm_error: LLMError | None,
    raw_output: str | None,
    parsed: Any,
    final: Any,
    reason_code: str | None,
    created_at: str,
) -> dict[str, Any]:
    usage_values = _usage_values(settings, usage, llm_error)
    parsed_json = _json(parsed.model_dump(mode="json")) if parsed is not None else None
    final_json = (
        _json(final.model_dump(mode="json"))
        if hasattr(final, "model_dump")
        else _json(final)
    )
    return {
        "id": audit_id,
        "request_id": request_id,
        "received_at": received_at,
        "source": source,
        "raw_text": raw_text,
        "status": status,
        "model": usage_values["model"],
        "prompt_version": settings.prompt_version,
        "as_of_date": as_of_date,
        "response_format": usage_values["response_format"],
        "temperature_sent": usage_values["temperature_sent"],
        "reasoning_effort": usage_values["reasoning_effort"],
        "stop_reason": usage_values["stop_reason"],
        "raw_output": raw_output,
        "parsed_result_json": parsed_json,
        "final_result_json": final_json,
        "reason_code": reason_code,
        "error": llm_error.safe_message if llm_error else None,
        "latency_ms": usage_values["latency_ms"],
        "input_tokens": usage_values["input_tokens"],
        "output_tokens": usage_values["output_tokens"],
        "created_at": created_at,
    }


def _duplicate_response(
    *,
    settings: Settings,
    existing: dict[str, Any],
    task: dict[str, Any] | None,
    text: str,
    source: str,
    external_id: str | None,
    as_of_date: str,
    received_at: str,
) -> dict[str, Any]:
    final = _final_from_ticket(existing)
    audit_id = _id("aud_")
    created_at = now_moscow()
    audit = _audit_payload(
        audit_id=audit_id,
        request_id=existing["request_id"],
        received_at=received_at,
        source=source,
        raw_text=text,
        status="duplicate",
        settings=settings,
        as_of_date=as_of_date,
        usage=None,
        llm_error=None,
        raw_output=None,
        parsed=None,
        final=final,
        reason_code="duplicate_external_id",
        created_at=created_at,
    )
    return {
        "request_id": existing["request_id"],
        "status": existing["status"],
        "result": final,
        "task": _task_info(task),
        "audit_id": audit_id,
        "duplicate": True,
        "_audit": audit,
    }


def process_ingest(
    *,
    settings: Settings,
    provider: LLMProvider,
    text: str,
    source: str = "website",
    external_id: str | None = None,
    as_of_date: str | None = None,
) -> dict[str, Any]:
    normalized_text = _normalize_input(settings, text)
    normalized_source = _normalize_source(source)
    normalized_external_id = _normalize_external_id(external_id)
    as_of_date = as_of_date or settings.current_as_of_date()
    received_at = now_moscow()

    settings.ensure_data_dir()
    if not settings.db_path.exists():
        init_db(settings.db_path)

    request_id = _id("req_")

    if normalized_external_id:
        with get_connection(settings.db_path) as conn:
            existing = find_ticket_by_external_id(
                conn, normalized_source, normalized_external_id
            )
            if existing:
                task = get_task_for_ticket(conn, existing["id"])
                response = _duplicate_response(
                    settings=settings,
                    existing=existing,
                    task=task,
                    text=normalized_text,
                    source=normalized_source,
                    external_id=normalized_external_id,
                    as_of_date=as_of_date,
                    received_at=received_at,
                )
                audit = response.pop("_audit")
                insert_audit(conn, audit)
                logger.info(
                    "ingest duplicate request_id=%s existing=%s",
                    request_id,
                    existing["request_id"],
                )
                return response

    response = None
    llm_error: LLMError | None = None
    try:
        response = provider.extract(normalized_text, as_of_date)
    except LLMError as exc:
        llm_error = exc
    except Exception as exc:  # noqa: BLE001 - never leak provider internals
        logger.error("unexpected LLM error type=%s", type(exc).__name__)
        llm_error = LLMRequestError("LLM request failed", reason_code="llm_error")

    if response is not None:
        qc_result = qc.apply_qc(normalized_text, response.parsed, as_of_date=as_of_date)
        parsed = response.parsed
        usage = response.usage
        raw_output = response.raw_output
    else:
        assert llm_error is not None
        qc_result = qc.apply_qc(
            normalized_text,
            None,
            error_reason_code=llm_error.reason_code,
            as_of_date=as_of_date,
        )
        parsed = None
        usage = llm_error.usage
        raw_output = llm_error.raw_output or None

    final = qc_result.final
    ticket_id = _id("tkt_")
    created_at = now_moscow()
    task_payload = _task_payload(
        final,
        request_id=request_id,
        ticket_id=ticket_id,
        created_at=created_at,
    )
    ticket_payload = _ticket_payload(
        final,
        qc_result,
        request_id=request_id,
        external_id=normalized_external_id,
        source=normalized_source,
        ticket_id=ticket_id,
        created_at=created_at,
    )
    webhook_row = build_outbox_row(
        settings,
        final,
        task_payload,
        status=qc_result.status,
        ticket_id=ticket_id,
        request_id=request_id,
        source=normalized_source,
        created_at=created_at,
    )

    audit_id = _id("aud_")
    audit_payload = _audit_payload(
        audit_id=audit_id,
        request_id=request_id,
        received_at=received_at,
        source=normalized_source,
        raw_text=normalized_text,
        status=_audit_status(llm_error, qc_result),
        settings=settings,
        as_of_date=as_of_date,
        usage=usage,
        llm_error=llm_error,
        raw_output=raw_output,
        parsed=parsed,
        final=final,
        reason_code=", ".join(qc_result.reason_codes)
        if qc_result.reason_codes
        else None,
        created_at=created_at,
    )

    try:
        with get_connection(settings.db_path) as conn:
            insert_audit(conn, audit_payload)
            insert_ticket(conn, ticket_payload)
            if task_payload is not None:
                insert_task(conn, task_payload)
                insert_task_event(
                    conn,
                    task_payload["id"],
                    "created",
                    "system",
                    "Задача создана автоматически",
                    created_at,
                )
            if webhook_row is not None:
                insert_webhook_outbox(conn, webhook_row)
    except sqlite3.IntegrityError:
        if normalized_external_id:
            with get_connection(settings.db_path) as conn:
                existing = find_ticket_by_external_id(
                    conn, normalized_source, normalized_external_id
                )
                if existing:
                    task = get_task_for_ticket(conn, existing["id"])
                    duplicate = _duplicate_response(
                        settings=settings,
                        existing=existing,
                        task=task,
                        text=normalized_text,
                        source=normalized_source,
                        external_id=normalized_external_id,
                        as_of_date=as_of_date,
                        received_at=received_at,
                    )
                    audit = duplicate.pop("_audit")
                    insert_audit(conn, audit)
                    return duplicate
        raise

    if webhook_row is not None:
        try:
            deliver_outbox(settings, webhook_row["id"])
        except Exception as exc:  # noqa: BLE001 - never fail ingest on webhook
            logger.error("webhook delivery failed type=%s", type(exc).__name__)

    logger.info(
        "ingest request_id=%s status=%s category=%s escalate=%s latency_ms=%s",
        request_id,
        qc_result.status,
        final.category.value,
        final.escalate,
        usage.latency_ms if usage else 0,
    )

    return {
        "request_id": request_id,
        "status": qc_result.status,
        "result": final.model_dump(mode="json"),
        "task": _task_info(task_payload),
        "audit_id": audit_id,
        "duplicate": False,
    }
