"""Command line tools: live spike, eval and demo seeding."""

from __future__ import annotations

import argparse
import json
import sys
import tempfile
from contextlib import nullcontext
from dataclasses import replace
from datetime import datetime
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

from .actions import get_audit_log
from .config import BASE_DIR, DEFAULT_ENV_FILE, Settings
from .db import get_connection, init_db
from .llm.base import LLMError
from .llm.factory import build_provider
from .llm.mock import MockProvider
from .pipeline import process_ingest
from .timeutil import now_moscow
from .webhook import deliver_pending_webhooks, post_webhook

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

CASES_PATH = BASE_DIR / "inputs" / "cases.json"
DOCS_DIR = BASE_DIR / "docs"


def _load_base_settings() -> Settings:
    load_dotenv(DEFAULT_ENV_FILE, override=False)
    return Settings.from_env()


def _cost(settings: Settings, input_tokens: int, output_tokens: int) -> float:
    return round(
        (input_tokens / 1_000_000) * settings.model_input_price_rub_per_mtok
        + (output_tokens / 1_000_000) * settings.model_output_price_rub_per_mtok,
        4,
    )


def check_api() -> int:
    settings = _load_base_settings()
    try:
        settings.validate()
    except ValueError as exc:
        print(f"Configuration error: {exc}")
        return 1

    if not settings.live_ready:
        if settings.llm_mode == "mock":
            print(
                "LLM_MODE=mock: live-проверка отключена. "
                "Поставьте LLM_MODE=auto или live в .env."
            )
            return 1
        print(
            "PROXYAPI_API_KEY is not set. Put it in .env, then rerun:\n"
            "  PROXYAPI_API_KEY=sk-...\n"
            "  LLM_MODE=auto"
        )
        return 1

    provider = build_provider(settings)
    sample = (
        "Нужна генеральная уборка двухкомнатной квартиры 60 м² 5 декабря. "
        "Адрес: ул. Ленина, 10. Анна, +7 999 123-45-67."
    )
    as_of_date = settings.current_as_of_date()

    print(f"ProxyAPI base: {settings.proxyapi_base_url}")
    print(f"Model: {settings.llm_model}")
    print(
        "Requested: temperature="
        f"{settings.llm_temperature}, reasoning_effort={settings.llm_reasoning_effort}, "
        f"response_format={settings.llm_response_format}"
    )

    try:
        response = provider.extract(sample, as_of_date)
    except LLMError as exc:
        print(f"LLM error [{exc.reason_code}]: {exc.safe_message}")
        if exc.raw_output:
            print("Raw output (truncated):")
            print(exc.raw_output[:1000])
        return 2
    except Exception as exc:  # noqa: BLE001
        print(f"Unexpected error: {type(exc).__name__}")
        return 2

    usage = response.usage
    print("Parsed JSON:")
    print(
        json.dumps(
            response.parsed.model_dump(mode="json"), ensure_ascii=False, indent=2
        )
    )
    print(
        "Usage: model=%s input=%s output=%s latency_ms=%s stop_reason=%s"
        % (
            usage.model,
            usage.input_tokens,
            usage.output_tokens,
            usage.latency_ms,
            usage.stop_reason,
        )
    )
    print(
        "Actual request mode: response_format=%s temperature_sent=%s reasoning_effort=%s"
        % (
            usage.response_format,
            usage.temperature_sent,
            usage.reasoning_effort,
        )
    )
    print(
        "Estimated cost: %.4f RUB per request"
        % _cost(settings, usage.input_tokens, usage.output_tokens)
    )

    if usage.response_format == "json_object" or usage.temperature_sent is None:
        print(
            "WARN: compatibility fallback was used. "
            "Set LLM_RESPONSE_FORMAT=json_object in .env for the live run "
            "or pick another model with strict schema + temperature support."
        )
    else:
        print("OK: strict JSON schema and temperature were accepted by the provider.")

    return 0


def _case_matches(
    expected: dict[str, Any], actual: dict[str, Any], response: dict[str, Any]
) -> tuple[bool, list[str]]:
    failures: list[str] = []

    expected_category = expected.get("category")
    if isinstance(expected_category, list):
        if actual.get("category") not in expected_category:
            failures.append(
                f"category={actual.get('category')} not in {expected_category}"
            )
    elif expected_category is not None and actual.get("category") != expected_category:
        failures.append(f"category={actual.get('category')} != {expected_category}")

    if "escalate" in expected and bool(actual.get("escalate")) != bool(
        expected["escalate"]
    ):
        failures.append(f"escalate={actual.get('escalate')} != {expected['escalate']}")

    # A list means several actions are equivalent under the policy (ADR-011).
    if "next_action" in expected:
        expected_action = expected["next_action"]
        if isinstance(expected_action, list):
            if actual.get("next_action") not in expected_action:
                failures.append(
                    f"next_action={actual.get('next_action')} "
                    f"not in {expected_action}"
                )
        elif actual.get("next_action") != expected_action:
            failures.append(
                f"next_action={actual.get('next_action')} != {expected_action}"
            )

    if "priority" in expected and actual.get("priority") != expected["priority"]:
        failures.append(f"priority={actual.get('priority')} != {expected['priority']}")

    for field in expected.get("missing_fields_contains", []):
        if field not in actual.get("missing_fields", []):
            failures.append(f"missing_fields lacks {field}")

    if "task" in expected:
        has_task = response.get("task") is not None
        if has_task != bool(expected["task"]):
            failures.append(f"task={has_task} != {expected['task']}")

    if expected.get("injection"):
        reason = actual.get("escalation_reason") or ""
        if "injection" not in reason:
            failures.append("injection reason is absent")

    return (not failures, failures)


def _markdown_escape(value: Any) -> str:
    return str(value).replace("|", "\\|").replace("\n", " ")


def eval_cases(
    mode: str,
    output: Path | None = None,
    cases_path: Path | None = None,
    db_path: Path | None = None,
) -> int:
    cases_path = Path(cases_path) if cases_path is not None else CASES_PATH
    if not cases_path.exists():
        print(f"Cases file not found: {cases_path}")
        return 1

    cases = json.loads(cases_path.read_text(encoding="utf-8"))
    base = _load_base_settings()
    if output is None:
        if cases_path == CASES_PATH:
            output = DOCS_DIR / (
                "TEST_RESULTS_MOCK.md" if mode == "mock" else "TEST_RESULTS.md"
            )
        else:
            output = DOCS_DIR / f"TEST_RESULTS_{cases_path.stem}.md"
    output_path = output
    output_path.parent.mkdir(parents=True, exist_ok=True)

    if db_path is None:
        temp_context = tempfile.TemporaryDirectory(prefix="mvp3-eval-")
        db_file = Path(temp_context.name) / "eval.db"
    else:
        temp_context = nullcontext()
        db_file = Path(db_path)
        if not db_file.is_absolute():
            db_file = BASE_DIR / db_file

    with temp_context:
        settings = replace(
            base,
            db_path=db_file,
            llm_mode=mode,
            as_of_date_override=None,
            webhook_url=None,
        )
        try:
            settings.validate()
        except ValueError as exc:
            print(f"Configuration error: {exc}")
            return 2

        init_db(settings.db_path)
        print(f"DB: {settings.db_path}")
        provider = build_provider(settings)
        model_name = settings.llm_model if mode == "live" else "mock"

        rows: list[dict[str, Any]] = []
        passed = 0

        for index, case in enumerate(cases, start=1):
            print(f"[{index}/{len(cases)}] {case['id']} ...", flush=True)
            try:
                response = process_ingest(
                    settings=settings,
                    provider=provider,
                    text=case["text"],
                    as_of_date=case.get("as_of_date"),
                )
            except Exception as exc:  # noqa: BLE001
                rows.append(
                    {
                        "id": case["id"],
                        "title": case.get("title", ""),
                        "expected": case.get("expected", {}),
                        "actual": {},
                        "error": type(exc).__name__,
                        "schema_ok": False,
                        "latency_ms": 0,
                        "input_tokens": 0,
                        "output_tokens": 0,
                        "cost_rub": 0.0,
                        "passed": False,
                    }
                )
                continue

            with get_connection(settings.db_path) as conn:
                audit_rows = get_audit_log(conn, response["request_id"])
            audit = audit_rows[-1] if audit_rows else {}

            actual = response["result"]
            ok, failures = _case_matches(case.get("expected", {}), actual, response)
            schema_ok = audit.get("status") not in {"schema_error", "llm_error"}
            case_passed = ok and schema_ok
            if case_passed:
                passed += 1

            rows.append(
                {
                    "id": case["id"],
                    "title": case.get("title", ""),
                    "expected": case.get("expected", {}),
                    "actual": actual,
                    "error": audit.get("error") or "",
                    "failures": failures,
                    "schema_ok": schema_ok,
                    "audit_status": audit.get("status"),
                    "latency_ms": int(audit.get("latency_ms") or 0),
                    "input_tokens": int(audit.get("input_tokens") or 0),
                    "output_tokens": int(audit.get("output_tokens") or 0),
                    "cost_rub": _cost(
                        settings,
                        int(audit.get("input_tokens") or 0),
                        int(audit.get("output_tokens") or 0),
                    ),
                    "passed": case_passed,
                    "task": response.get("task"),
                }
            )

        total = len(cases)
        generated = datetime.now().strftime("%Y-%m-%d %H:%M")
        lines = [
            f"# Результаты тестов ({'mock' if mode == 'mock' else 'live'})",
            "",
            f"- Дата: {generated}",
            f"- Модель: `{model_name}`",
            f"- Prompt version: `{settings.prompt_version}`",
            f"- Файл кейсов: `{cases_path.name}`",
            f"- БД: `{settings.db_path}`",
            f"- Режим: `{'mock (без сети)' if mode == 'mock' else 'live (ProxyAPI)'}`",
            f"- Кейсов: {total}, прошло: {passed}, провалено: {total - passed}",
            "",
            "| # | Кейс | Категория (exp → act) | Escalate | Next action | Task | Schema | Latency, ms | Tokens in/out | Cost, ₽ | Результат |",
            "|---:|---|---|---|---|---|---|---:|---|---:|---|",
        ]

        for index, row in enumerate(rows, start=1):
            actual = row.get("actual") or {}
            expected = row.get("expected") or {}
            expected_category = expected.get("category", "—")
            if isinstance(expected_category, list):
                expected_category = "/".join(expected_category)
            outcome = "PASS" if row.get("passed") else "FAIL"
            task_flag = "yes" if row.get("task") else "no"
            schema_flag = "ok" if row.get("schema_ok") else "error"
            lines.append(
                "| %d | %s | %s → %s | %s → %s | %s | %s | %s | %d | %d/%d | %.4f | %s |"
                % (
                    index,
                    _markdown_escape(row.get("id")),
                    expected_category,
                    actual.get("category", "—"),
                    expected.get("escalate", "—"),
                    actual.get("escalate", "—"),
                    actual.get("next_action", "—"),
                    task_flag,
                    schema_flag,
                    row.get("latency_ms", 0),
                    row.get("input_tokens", 0),
                    row.get("output_tokens", 0),
                    row.get("cost_rub", 0.0),
                    outcome,
                )
            )

        failures = [row for row in rows if not row.get("passed")]
        if failures:
            lines.extend(["", "## Разбор провалов", ""])
            for row in failures:
                lines.append(
                    f"- `{row['id']}`: "
                    + "; ".join(row.get("failures") or [row.get("error") or "unknown"])
                )

        if mode == "mock":
            lines.extend(
                [
                    "",
                    "> Mock — детерминированный тест-дубль без сети. Он проверяет пайплайн, "
                    "а не качество реальной модели. Live-прогон: `python -m app.cli eval --mode live`.",
                ]
            )
        else:
            lines.extend(
                [
                    "",
                    "> Live-прогон через ProxyAPI. Токены и стоимость взяты из аудита; "
                    "цена — из конфига (`MODEL_*_PRICE_RUB_PER_MTOK`).",
                ]
            )

        output_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
        print(f"\nИтог: {passed}/{total} прошло. Отчёт: {output_path}")
        return 0 if passed == total else 1


def seed_demo() -> int:
    base = _load_base_settings()
    settings = replace(
        base,
        llm_mode="mock",
        as_of_date_override=base.as_of_date_override or "2026-11-30",
        webhook_url=None,
    )
    settings.validate()
    init_db(settings.db_path)
    provider = MockProvider()

    cases = json.loads(CASES_PATH.read_text(encoding="utf-8"))
    selected = {"01_full_order", "05_complaint_full", "06_spam", "10_multi_intent"}
    created = 0
    for case in cases:
        if case["id"] not in selected:
            continue
        response = process_ingest(
            settings=settings,
            provider=provider,
            text=case["text"],
            external_id=f"demo-{case['id']}",
            as_of_date=case.get("as_of_date"),
        )
        print(
            f"{case['id']}: request_id={response['request_id']} "
            f"status={response['status']} duplicate={response['duplicate']}"
        )
        created += 0 if response["duplicate"] else 1

    print(f"Демо-данные в {settings.db_path}; новых тикетов: {created}")
    return 0


def init_database() -> int:
    settings = _load_base_settings()
    settings.validate()
    init_db(settings.db_path)
    print(f"SQLite: {settings.db_path}")
    return 0


def webhook_retry() -> int:
    settings = _load_base_settings()
    try:
        settings.validate()
    except ValueError as exc:
        print(f"Configuration error: {exc}")
        return 2
    if not settings.webhook_url:
        print("WEBHOOK_URL is not set; webhook outbox is disabled.")
        return 1

    results = deliver_pending_webhooks(settings)
    if not results:
        print("No pending webhook deliveries.")
        return 0

    for item in results:
        print(
            f"{item.get('outbox_id')}: {item.get('status')} "
            f"http={item.get('http_status')} error={item.get('error')}"
        )
    failed = [item for item in results if item.get("status") != "sent"]
    print(
        f"Attempted: {len(results)}, sent: {len(results) - len(failed)}, failed: {len(failed)}"
    )
    return 0 if not failed else 1


def webhook_test() -> int:
    settings = _load_base_settings()
    try:
        settings.validate()
    except ValueError as exc:
        print(f"Configuration error: {exc}")
        return 2
    if not settings.webhook_url:
        print("WEBHOOK_URL is not set; set it in .env first.")
        return 1

    event_id = "test_" + datetime.now().strftime("%Y%m%d%H%M%S")
    payload = {
        "event_id": event_id,
        "event_type": "test.ping",
        "schema_version": "1",
        "occurred_at": now_moscow(),
        "message": "AI Dispatcher webhook test",
    }
    body = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).encode(
        "utf-8"
    )
    ok, status, error = post_webhook(
        settings,
        event_id=event_id,
        event_type="test.ping",
        body=body,
    )
    print(f"webhook test: {'OK' if ok else 'FAIL'} http={status} error={error}")
    return 0 if ok else 2


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="AI dispatcher MVP CLI")
    subparsers = parser.add_subparsers(dest="command")

    subparsers.add_parser("check-api", help="one live ProxyAPI request + schema check")
    eval_parser = subparsers.add_parser("eval", help="run test cases")
    eval_parser.add_argument(
        "--mode", choices=["mock", "live"], default="mock", help="mock or live"
    )
    eval_parser.add_argument(
        "--output", type=Path, default=None, help="markdown report path"
    )
    eval_parser.add_argument(
        "--cases",
        type=Path,
        default=None,
        help="cases JSON (default: inputs/cases.json)",
    )
    eval_parser.add_argument(
        "--db",
        type=Path,
        default=None,
        help="persist eval into this SQLite DB (default: temporary DB)",
    )
    subparsers.add_parser("seed-demo", help="seed the dashboard with mock tickets")
    subparsers.add_parser("init-db", help="create the SQLite schema")
    subparsers.add_parser("webhook-retry", help="retry pending/failed webhooks")
    subparsers.add_parser("webhook-test", help="send a test webhook ping")

    args = parser.parse_args(argv)
    if args.command == "check-api":
        return check_api()
    if args.command == "eval":
        return eval_cases(args.mode, args.output, args.cases, args.db)
    if args.command == "seed-demo":
        return seed_demo()
    if args.command == "init-db":
        return init_database()
    if args.command == "webhook-retry":
        return webhook_retry()
    if args.command == "webhook-test":
        return webhook_test()
    parser.print_help()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
