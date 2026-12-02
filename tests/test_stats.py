from __future__ import annotations

from app.db import get_connection
from app.llm.mock import MockProvider
from app.pipeline import process_ingest
from app.stats import compute_stats


def test_stats_are_computed_from_rows(settings, case_by_id) -> None:
    for case_id in ("01_full_order", "05_complaint_full", "03_price_no_contact"):
        process_ingest(
            settings=settings,
            provider=MockProvider(),
            text=case_by_id[case_id]["text"],
            as_of_date="2026-11-30",
        )

    with get_connection(settings.db_path) as conn:
        stats = compute_stats(conn, settings)

    assert stats["total"] == 3
    assert stats["processed"] == 2
    assert stats["escalated"] == 1
    assert stats["requires_human"] == 2
    assert stats["open_tasks"] == 3
    assert stats["closed_tasks"] == 0
    assert stats["by_category"]["new_order"] == 1
    assert stats["by_category"]["complaint"] == 1
    assert stats["by_category"]["price_inquiry"] == 1
    assert stats["auto_rate"] == round(2 / 3, 4)

    # 2 processed * (6-2) + 1 escalated * (6-7) = 7 minutes
    assert stats["saved_hours"] == round(7 / 60, 2)
    assert stats["savings_rub"] == round((7 / 60) * 800, 2)
    assert stats["llm_cost_rub"] > 0
    assert stats["costs_rub"] == round(stats["llm_cost_rub"] + 500, 2)
    assert stats["net_savings_rub"] == round(
        stats["savings_rub"] - stats["costs_rub"], 2
    )
    assert stats["assumptions"]["manual_triage_minutes"] == 6
    assert stats["model"] == settings.llm_model
