"""Environment-driven configuration. Secrets live only in .env."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from datetime import date, datetime
from functools import lru_cache
from pathlib import Path
from urllib.parse import urlparse
from zoneinfo import ZoneInfo

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_ENV_FILE = BASE_DIR / ".env"


def _env_str(name: str, default: str | None = None) -> str | None:
    value = os.environ.get(name)
    if value is None:
        return default
    value = value.strip()
    return value or default


def _env_required_str(name: str) -> str | None:
    value = os.environ.get(name)
    if value is None:
        return None
    value = value.strip()
    return value or None


def _env_int(name: str, default: int) -> int:
    raw = _env_str(name)
    if raw is None:
        return default
    try:
        return int(raw)
    except ValueError:
        raise ValueError(f"{name} must be an integer") from None


def _env_float(name: str, default: float) -> float:
    raw = _env_str(name)
    if raw is None:
        return default
    try:
        return float(raw.replace(",", "."))
    except ValueError:
        raise ValueError(f"{name} must be a number") from None


def _env_bool(name: str, default: bool) -> bool:
    raw = _env_str(name)
    if raw is None:
        return default
    return raw.lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    # ProxyAPI / LLM
    proxyapi_api_key: str | None = field(default=None, repr=False)
    proxyapi_base_url: str = "https://api.proxyapi.ru/v1"
    llm_model: str = "openai/gpt-6-luna"
    llm_temperature: float = 0.2
    llm_reasoning_effort: str | None = "none"
    llm_max_tokens: int = 1200
    llm_response_format: str = "json_schema"
    llm_mode: str = "auto"
    llm_timeout_seconds: float = 30.0

    # Application
    db_path: Path = BASE_DIR / "data" / "app.db"
    max_input_chars: int = 10000
    prompt_version: str = "v1"
    as_of_date_override: str | None = None

    # Webhook (Phase 3; disabled when WEBHOOK_URL is empty)
    webhook_url: str | None = None
    webhook_secret: str | None = field(default=None, repr=False)
    webhook_timeout_seconds: float = 5.0
    webhook_skip_spam: bool = True

    # ROI assumptions
    manual_triage_minutes: float = 6.0
    auto_review_minutes: float = 2.0
    escalation_minutes: float = 7.0
    hourly_cost_rub: float = 800.0
    model_input_price_rub_per_mtok: float = 30.0
    model_output_price_rub_per_mtok: float = 150.0
    vps_cost_rub: float = 500.0

    @classmethod
    def from_env(cls) -> "Settings":
        api_key = _env_required_str("PROXYAPI_API_KEY")
        if api_key and ("REPLACE" in api_key.upper() or api_key == "sk-..."):
            api_key = None

        db_path_raw = _env_str("DB_PATH", "data/app.db") or "data/app.db"
        db_path = Path(db_path_raw)
        if not db_path.is_absolute():
            db_path = BASE_DIR / db_path

        reasoning_raw = os.environ.get("LLM_REASONING_EFFORT", "none")
        reasoning = reasoning_raw.strip() if reasoning_raw is not None else ""
        reasoning_effort = reasoning or None

        return cls(
            proxyapi_api_key=api_key,
            proxyapi_base_url=_env_str(
                "PROXYAPI_BASE_URL", "https://api.proxyapi.ru/v1"
            )
            or "https://api.proxyapi.ru/v1",
            llm_model=_env_str("LLM_MODEL", "openai/gpt-6-luna") or "openai/gpt-6-luna",
            llm_temperature=_env_float("LLM_TEMPERATURE", 0.2),
            llm_reasoning_effort=reasoning_effort,
            llm_max_tokens=_env_int("LLM_MAX_TOKENS", 1200),
            llm_response_format=_env_str("LLM_RESPONSE_FORMAT", "json_schema")
            or "json_schema",
            llm_mode=_env_str("LLM_MODE", "auto") or "auto",
            llm_timeout_seconds=_env_float("LLM_TIMEOUT_SECONDS", 30.0),
            db_path=db_path,
            max_input_chars=_env_int("MAX_INPUT_CHARS", 10000),
            prompt_version=_env_str("PROMPT_VERSION", "v1") or "v1",
            as_of_date_override=_env_str("APP_AS_OF_DATE"),
            webhook_url=_env_str("WEBHOOK_URL"),
            webhook_secret=_env_required_str("WEBHOOK_SECRET"),
            webhook_timeout_seconds=_env_float("WEBHOOK_TIMEOUT_SECONDS", 5.0),
            webhook_skip_spam=_env_bool("WEBHOOK_SKIP_SPAM", True),
            manual_triage_minutes=_env_float("MANUAL_TRIAGE_MINUTES", 6.0),
            auto_review_minutes=_env_float("AUTO_REVIEW_MINUTES", 2.0),
            escalation_minutes=_env_float("ESCALATION_MINUTES", 7.0),
            hourly_cost_rub=_env_float("HOURLY_COST_RUB", 800.0),
            model_input_price_rub_per_mtok=_env_float(
                "MODEL_INPUT_PRICE_RUB_PER_MTOK", 30.0
            ),
            model_output_price_rub_per_mtok=_env_float(
                "MODEL_OUTPUT_PRICE_RUB_PER_MTOK", 150.0
            ),
            vps_cost_rub=_env_float("VPS_COST_RUB", 500.0),
        )

    def validate(self) -> None:
        if self.llm_mode not in {"auto", "live", "mock"}:
            raise ValueError("LLM_MODE must be one of: auto, live, mock")
        if self.llm_response_format not in {"json_schema", "json_object"}:
            raise ValueError("LLM_RESPONSE_FORMAT must be json_schema or json_object")
        if not 0.0 <= self.llm_temperature <= 2.0:
            raise ValueError("LLM_TEMPERATURE must be between 0 and 2")
        if self.llm_max_tokens <= 0:
            raise ValueError("LLM_MAX_TOKENS must be positive")
        if self.max_input_chars <= 0:
            raise ValueError("MAX_INPUT_CHARS must be positive")
        if self.as_of_date_override:
            try:
                date.fromisoformat(self.as_of_date_override)
            except ValueError:
                raise ValueError("APP_AS_OF_DATE must be YYYY-MM-DD") from None
        if self.webhook_url:
            parsed = urlparse(self.webhook_url)
            if parsed.scheme not in {"http", "https"} or not parsed.netloc:
                raise ValueError("WEBHOOK_URL must be an http(s) URL")
        if self.webhook_timeout_seconds <= 0:
            raise ValueError("WEBHOOK_TIMEOUT_SECONDS must be positive")
        if self.llm_mode == "live" and not self.proxyapi_api_key:
            raise ValueError(
                "PROXYAPI_API_KEY is not set. Put it in .env (never commit .env)."
            )

    @property
    def effective_mode(self) -> str:
        if self.llm_mode == "live":
            return "live"
        if self.llm_mode == "mock":
            return "mock"
        return "live" if self.proxyapi_api_key else "mock"

    @property
    def live_ready(self) -> bool:
        return self.effective_mode == "live" and bool(self.proxyapi_api_key)

    def current_as_of_date(self) -> str:
        if self.as_of_date_override:
            return self.as_of_date_override
        return datetime.now(ZoneInfo("Europe/Moscow")).date().isoformat()

    def ensure_data_dir(self) -> None:
        self.db_path.parent.mkdir(parents=True, exist_ok=True)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    load_dotenv(DEFAULT_ENV_FILE, override=False)
    settings = Settings.from_env()
    settings.validate()
    return settings


def reset_settings_cache() -> None:
    get_settings.cache_clear()
