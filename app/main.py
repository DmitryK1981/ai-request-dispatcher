"""FastAPI application: ingest API, JSON API and the local task dashboard."""

from __future__ import annotations

import logging
import secrets
from contextlib import asynccontextmanager
from functools import partial
from pathlib import Path
from typing import Any
from urllib.parse import parse_qs

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import ValidationError
from starlette.concurrency import run_in_threadpool

from . import __version__
from .actions import (
    assign_task,
    close_task,
    get_audit_log,
    get_task_for_ticket,
    get_ticket,
    list_task_events,
    list_tickets,
    reopen_task,
)
from .config import Settings, get_settings
from .db import get_connection, init_db
from .llm.factory import build_provider
from .pipeline import InputValidationError, process_ingest
from .schemas import Category, IngestRequest, IngestResponse
from .stats import compute_stats
from .ui import (
    CATEGORY_LABELS,
    STATUS_LABELS,
    register_filters,
)

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s %(message)s",
)
logger = logging.getLogger(__name__)

BASE_DIR = Path(__file__).resolve().parent.parent
TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"
STATIC_DIR = Path(__file__).resolve().parent / "static"


def _validation_errors(exc: ValidationError) -> list[dict[str, Any]]:
    return [
        {
            "loc": list(error.get("loc", [])),
            "msg": error.get("msg", "invalid value"),
            "type": error.get("type", "value_error"),
        }
        for error in exc.errors()
    ]


def _validate_filters(
    status: str | None, category: str | None, limit: int
) -> tuple[str | None, str | None, int]:
    status = status or None
    category = category or None
    if status and status not in {"processed", "escalated"}:
        raise HTTPException(
            status_code=422, detail="status must be processed or escalated"
        )
    if category and category not in {item.value for item in Category}:
        raise HTTPException(status_code=422, detail="unknown category")
    return status, category, max(1, min(int(limit), 200))


async def _read_action_data(
    request: Request,
) -> tuple[dict[str, Any] | None, str]:
    content_type = request.headers.get("content-type", "").split(";")[0].strip().lower()
    if content_type == "application/json":
        try:
            data = await request.json()
        except Exception:
            return None, "json"
        if not isinstance(data, dict):
            return None, "json"
        return data, "json"

    if content_type in {"", "application/x-www-form-urlencoded"}:
        body = await request.body()
        try:
            text = body.decode("utf-8")
        except UnicodeDecodeError:
            return None, "form"
        parsed = parse_qs(text, keep_blank_values=True)
        return {key: values[-1] for key, values in parsed.items()}, "form"

    return None, "unsupported"


def _check_csrf(request: Request, data: dict[str, Any], expected: str) -> bool:
    provided = str(
        data.get("csrf_token") or request.headers.get("X-CSRF-Token", "") or ""
    )
    return bool(provided) and secrets.compare_digest(provided, expected)


def _actor(data: dict[str, Any]) -> str:
    value = str(data.get("actor") or "local").strip()[:60]
    return value or "local"


def _note(data: dict[str, Any]) -> str | None:
    value = str(data.get("note") or "").strip()[:500]
    return value or None


def _wants_json(request: Request) -> bool:
    content_type = request.headers.get("content-type", "").split(";")[0].strip().lower()
    accept = request.headers.get("accept", "")
    return content_type == "application/json" or "application/json" in accept


def _action_response(
    request: Request,
    ticket_id: str,
    task: dict[str, Any],
    event: dict[str, Any] | None,
) -> JSONResponse | RedirectResponse:
    if _wants_json(request):
        return JSONResponse({"task": task, "event": event})
    return RedirectResponse(url=f"/tickets/{ticket_id}", status_code=303)


def create_app(
    settings: Settings | None = None,
    provider: Any | None = None,
) -> FastAPI:
    settings = settings or get_settings()
    settings.validate()
    settings.ensure_data_dir()
    init_db(settings.db_path)

    provider = provider or build_provider(settings)
    csrf_token = secrets.token_urlsafe(32)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        logger.info(
            "starting version=%s llm_mode=%s model=%s prompt_version=%s",
            __version__,
            settings.effective_mode,
            settings.llm_model,
            settings.prompt_version,
        )
        yield

    app = FastAPI(
        title="AI Dispatcher MVP",
        description=(
            "Вход → LLM → контроль качества → SQLite. "
            "Демо для обработки входящих обращений клининговой компании."
        ),
        version=__version__,
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.state.provider = provider
    app.state.csrf_token = csrf_token

    templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
    register_filters(templates.env)
    app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.post("/ingest")
    async def ingest(request: Request) -> JSONResponse:
        content_type = (
            request.headers.get("content-type", "").split(";")[0].strip().lower()
        )

        if content_type == "application/json":
            try:
                payload = await request.json()
            except Exception:
                return JSONResponse(
                    status_code=422, content={"detail": "Invalid JSON body"}
                )
            try:
                parsed = IngestRequest.model_validate(payload)
            except ValidationError as exc:
                return JSONResponse(
                    status_code=422,
                    content={"detail": _validation_errors(exc)},
                )
            text = parsed.text
            source = parsed.source
            external_id = parsed.external_id
        elif content_type in {"", "text/plain", "application/text"}:
            body = await request.body()
            try:
                raw_text = body.decode("utf-8")
            except UnicodeDecodeError:
                return JSONResponse(
                    status_code=422, content={"detail": "Body must be UTF-8 text"}
                )
            try:
                parsed = IngestRequest(text=raw_text)
            except ValidationError as exc:
                return JSONResponse(
                    status_code=422,
                    content={"detail": _validation_errors(exc)},
                )
            text = parsed.text
            source = parsed.source
            external_id = parsed.external_id
        else:
            return JSONResponse(
                status_code=415,
                content={"detail": "Use application/json or text/plain"},
            )

        try:
            result = await run_in_threadpool(
                partial(
                    process_ingest,
                    settings=settings,
                    provider=provider,
                    text=text,
                    source=source,
                    external_id=external_id,
                )
            )
            response = IngestResponse.model_validate(result)
            return JSONResponse(
                status_code=200, content=response.model_dump(mode="json")
            )
        except InputValidationError as exc:
            return JSONResponse(status_code=422, content={"detail": str(exc)})
        except Exception as exc:  # noqa: BLE001 - do not leak internals
            logger.error("ingest failed type=%s", type(exc).__name__)
            return JSONResponse(
                status_code=500, content={"detail": "Internal processing error"}
            )

    @app.get("/requests")
    def list_requests(
        status: str | None = None,
        category: str | None = None,
        human: bool = False,
        limit: int = 200,
    ) -> list[dict[str, Any]]:
        status, category, limit = _validate_filters(status, category, limit)
        with get_connection(settings.db_path) as conn:
            return list_tickets(
                conn,
                status=status,
                category=category,
                human_only=human,
                limit=limit,
            )

    @app.get("/requests/{ticket_id}")
    def get_request(ticket_id: str) -> dict[str, Any]:
        with get_connection(settings.db_path) as conn:
            ticket = get_ticket(conn, ticket_id)
            if ticket is None:
                raise HTTPException(status_code=404, detail="Ticket not found")
            task = get_task_for_ticket(conn, ticket_id)
            events = list_task_events(conn, task["id"]) if task else []
            audit = get_audit_log(conn, ticket["request_id"])
        return {
            "ticket": ticket,
            "task": task,
            "events": events,
            "audit": audit,
        }

    @app.get("/csrf")
    def csrf() -> JSONResponse:
        return JSONResponse(
            {"csrf_token": csrf_token},
            headers={"Cache-Control": "no-store"},
        )

    @app.post("/tasks/{task_id}/assign")
    async def assign_task_route(request: Request, task_id: str):
        data, kind = await _read_action_data(request)
        if kind == "unsupported":
            return JSONResponse(
                status_code=415,
                content={"detail": "Use application/json or form-encoded data"},
            )
        if data is None:
            return JSONResponse(
                status_code=422, content={"detail": "Invalid request body"}
            )
        if not _check_csrf(request, data, csrf_token):
            return JSONResponse(
                status_code=403, content={"detail": "Invalid CSRF token"}
            )

        assigned_to = str(data.get("assigned_to") or "").strip()[:60]
        if not assigned_to:
            return JSONResponse(
                status_code=422, content={"detail": "assigned_to is required"}
            )

        with get_connection(settings.db_path) as conn:
            task, event = assign_task(
                conn,
                task_id,
                assigned_to,
                actor=_actor(data),
                note=_note(data),
            )
        if task is None:
            raise HTTPException(status_code=404, detail="Task not found")
        return _action_response(request, task["ticket_id"], task, event)

    @app.post("/tasks/{task_id}/close")
    async def close_task_route(request: Request, task_id: str):
        data, kind = await _read_action_data(request)
        if kind == "unsupported":
            return JSONResponse(
                status_code=415,
                content={"detail": "Use application/json or form-encoded data"},
            )
        if data is None:
            return JSONResponse(
                status_code=422, content={"detail": "Invalid request body"}
            )
        if not _check_csrf(request, data, csrf_token):
            return JSONResponse(
                status_code=403, content={"detail": "Invalid CSRF token"}
            )

        with get_connection(settings.db_path) as conn:
            task, event = close_task(
                conn,
                task_id,
                actor=_actor(data),
                note=_note(data),
            )
        if task is None:
            raise HTTPException(status_code=404, detail="Task not found")
        return _action_response(request, task["ticket_id"], task, event)

    @app.post("/tasks/{task_id}/reopen")
    async def reopen_task_route(request: Request, task_id: str):
        data, kind = await _read_action_data(request)
        if kind == "unsupported":
            return JSONResponse(
                status_code=415,
                content={"detail": "Use application/json or form-encoded data"},
            )
        if data is None:
            return JSONResponse(
                status_code=422, content={"detail": "Invalid request body"}
            )
        if not _check_csrf(request, data, csrf_token):
            return JSONResponse(
                status_code=403, content={"detail": "Invalid CSRF token"}
            )

        with get_connection(settings.db_path) as conn:
            task, event = reopen_task(
                conn,
                task_id,
                actor=_actor(data),
                note=_note(data),
            )
        if task is None:
            raise HTTPException(status_code=404, detail="Task not found")
        return _action_response(request, task["ticket_id"], task, event)

    @app.get("/audit/{request_id}")
    def get_audit(request_id: str) -> dict[str, Any]:
        with get_connection(settings.db_path) as conn:
            audit = get_audit_log(conn, request_id)
        if not audit:
            raise HTTPException(status_code=404, detail="Audit record not found")
        return {"request_id": request_id, "items": audit}

    @app.get("/stats")
    def get_stats() -> dict[str, Any]:
        with get_connection(settings.db_path) as conn:
            return compute_stats(conn, settings)

    @app.get("/health")
    def health() -> dict[str, Any]:
        db_status = "ok"
        try:
            with get_connection(settings.db_path) as conn:
                conn.execute("SELECT 1")
        except Exception:
            db_status = "error"
        return {
            "status": "ok" if db_status == "ok" else "degraded",
            "version": __version__,
            "llm_mode": settings.effective_mode,
            "model": settings.llm_model,
            "prompt_version": settings.prompt_version,
            "db": db_status,
            "task_workflow": "local",
        }

    @app.get("/", response_class=HTMLResponse)
    def dashboard(
        request: Request,
        status: str | None = None,
        category: str | None = None,
        human: bool = False,
        limit: int = 200,
    ) -> HTMLResponse:
        status, category, limit = _validate_filters(status, category, limit)
        with get_connection(settings.db_path) as conn:
            tickets = list_tickets(
                conn,
                status=status,
                category=category,
                human_only=human,
                limit=limit,
            )
            stats = compute_stats(conn, settings)
        return templates.TemplateResponse(
            request=request,
            name="index.html",
            context={
                "request": request,
                "tickets": tickets,
                "stats": stats,
                "filters": {
                    "status": status or "",
                    "category": category or "",
                    "human": human,
                    "limit": limit,
                },
                "categories": [
                    (item.value, CATEGORY_LABELS[item.value]) for item in Category
                ],
                "statuses": [
                    ("processed", STATUS_LABELS["processed"]),
                    ("escalated", STATUS_LABELS["escalated"]),
                ],
                "mode": settings.effective_mode,
                "model": settings.llm_model,
            },
        )

    @app.get("/tickets/{ticket_id}", response_class=HTMLResponse)
    def ticket_page(request: Request, ticket_id: str) -> HTMLResponse:
        with get_connection(settings.db_path) as conn:
            ticket = get_ticket(conn, ticket_id)
            if ticket is None:
                raise HTTPException(status_code=404, detail="Ticket not found")
            task = get_task_for_ticket(conn, ticket_id)
            events = list_task_events(conn, task["id"]) if task else []
            audit = get_audit_log(conn, ticket["request_id"])
        return templates.TemplateResponse(
            request=request,
            name="ticket.html",
            context={
                "request": request,
                "ticket": ticket,
                "task": task,
                "events": events,
                "audit": audit,
                "csrf_token": csrf_token,
                "mode": settings.effective_mode,
                "model": settings.llm_model,
            },
        )

    return app


app = create_app()
