from __future__ import annotations

import os

import pytest
from dotenv import load_dotenv

from app.config import BASE_DIR, DEFAULT_ENV_FILE, Settings
from app.llm.proxyapi import ProxyAPIProvider

load_dotenv(DEFAULT_ENV_FILE, override=False)

RUN_LIVE = os.environ.get("RUN_LIVE") == "1"
KEY = os.environ.get("PROXYAPI_API_KEY") or ""
HAS_KEY = bool(KEY) and "REPLACE" not in KEY.upper()


@pytest.mark.skipif(
    not (RUN_LIVE and HAS_KEY),
    reason="Set RUN_LIVE=1 and PROXYAPI_API_KEY in .env to run the live smoke test",
)
def test_live_structured_output(tmp_path) -> None:
    settings = Settings(
        proxyapi_api_key=KEY,
        llm_mode="live",
        db_path=tmp_path / "live.db",
        as_of_date_override="2026-11-30",
    )
    settings.validate()
    provider = ProxyAPIProvider(settings)
    response = provider.extract(
        "Нужна генеральная уборка 60 м² 5 декабря, ул. Ленина, 10. "
        "Анна, +7 999 123-45-67.",
        "2026-11-30",
    )
    assert response.parsed.category.value == "new_order"
    assert response.usage.input_tokens > 0
    assert response.usage.output_tokens > 0
    print(
        "live usage:",
        response.usage,
        "prompt:",
        (BASE_DIR / "prompts" / "system_v1.txt").exists(),
    )
