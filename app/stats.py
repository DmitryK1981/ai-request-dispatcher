"""KPI and conservative ROI estimates computed from actual rows."""

from __future__ import annotations

import sqlite3
from typing import Any

from .config import Settings


def _scalar(conn: sqlite3.Connection, sql: str, params: tuple[Any, ...] = ()) -> Any:
    row = conn.execute(sql, params).fetchone()
    return row[0] if row is not None else 0


def compute_stats(conn: sqlite3.Connection, settings: Settings) -> dict[str, Any]:
    total = int(_scalar(conn, "SELECT COUNT(*) FROM tickets"))
    processed = int(
        _scalar(conn, "SELECT COUNT(*) FROM tickets WHERE status = 'processed'")
    )
    escalated = int(
        _scalar(conn, "SELECT COUNT(*) FROM tickets WHERE status = 'escalated'")
    )
    requires_human = int(
        _scalar(
            conn,
            "SELECT COUNT(*) FROM tickets "
            "WHERE escalate = 1 OR next_action = 'route_to_human'",
        )
    )
    open_tasks = int(
        _scalar(conn, "SELECT COUNT(*) FROM manager_tasks WHERE status = 'open'")
    )
    closed_tasks = int(
        _scalar(conn, "SELECT COUNT(*) FROM manager_tasks WHERE status = 'closed'")
    )

    by_category = {
        row["category"]: int(row["count"])
        for row in conn.execute(
            "SELECT category, COUNT(*) AS count FROM tickets GROUP BY category"
        ).fetchall()
    }

    usage = conn.execute(
        "SELECT COALESCE(SUM(input_tokens), 0) AS input_tokens, "
        "COALESCE(SUM(output_tokens), 0) AS output_tokens, "
        "COALESCE(AVG(latency_ms), 0) AS avg_latency_ms "
        "FROM audit_log WHERE status IN ('success', 'escalated')"
    ).fetchone()

    input_tokens = int(usage["input_tokens"] or 0)
    output_tokens = int(usage["output_tokens"] or 0)
    avg_latency_ms = round(float(usage["avg_latency_ms"] or 0), 1)

    llm_cost_rub = round(
        (input_tokens / 1_000_000) * settings.model_input_price_rub_per_mtok
        + (output_tokens / 1_000_000) * settings.model_output_price_rub_per_mtok,
        2,
    )

    saved_minutes = processed * (
        settings.manual_triage_minutes - settings.auto_review_minutes
    ) + escalated * (settings.manual_triage_minutes - settings.escalation_minutes)
    saved_hours = round(saved_minutes / 60, 2)
    savings_rub = round((saved_minutes / 60) * settings.hourly_cost_rub, 2)
    costs_rub = round(llm_cost_rub + settings.vps_cost_rub, 2)
    net_savings_rub = round(savings_rub - costs_rub, 2)

    auto_rate = round(processed / total, 4) if total else 0.0
    cost_per_request_rub = round(llm_cost_rub / total, 4) if total else 0.0

    return {
        "total": total,
        "processed": processed,
        "escalated": escalated,
        "requires_human": requires_human,
        "open_tasks": open_tasks,
        "closed_tasks": closed_tasks,
        "auto_rate": auto_rate,
        "by_category": by_category,
        "input_tokens": input_tokens,
        "output_tokens": output_tokens,
        "avg_latency_ms": avg_latency_ms,
        "llm_cost_rub": llm_cost_rub,
        "savings_rub": savings_rub,
        "costs_rub": costs_rub,
        "net_savings_rub": net_savings_rub,
        "saved_hours": saved_hours,
        "cost_per_request_rub": cost_per_request_rub,
        "model": settings.llm_model,
        "assumptions": {
            "requests_per_month": 400,
            "manual_triage_minutes": settings.manual_triage_minutes,
            "auto_review_minutes": settings.auto_review_minutes,
            "escalation_minutes": settings.escalation_minutes,
            "hourly_cost_rub": settings.hourly_cost_rub,
            "model_input_price_rub_per_mtok": settings.model_input_price_rub_per_mtok,
            "model_output_price_rub_per_mtok": settings.model_output_price_rub_per_mtok,
            "vps_cost_rub": settings.vps_cost_rub,
        },
    }
