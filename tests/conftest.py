from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Tests must be offline and deterministic even if a developer has a live .env.
os.environ["LLM_MODE"] = "mock"

from fastapi.testclient import TestClient  # noqa: E402

from app.config import Settings  # noqa: E402
from app.llm.mock import MockProvider  # noqa: E402
from app.main import create_app  # noqa: E402


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        llm_mode="mock",
        db_path=tmp_path / "test.db",
        as_of_date_override="2026-11-30",
    )


@pytest.fixture
def app(settings: Settings):
    return create_app(settings=settings, provider=MockProvider())


@pytest.fixture
def client(app):
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(scope="session")
def cases() -> list[dict]:
    path = ROOT / "inputs" / "cases.json"
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.fixture(scope="session")
def case_by_id(cases: list[dict]) -> dict[str, dict]:
    return {case["id"]: case for case in cases}
