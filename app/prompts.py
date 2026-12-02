"""Versioned prompt loading."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
PROMPTS_DIR = BASE_DIR / "prompts"


@lru_cache(maxsize=8)
def _load_template(version: str) -> str:
    path = PROMPTS_DIR / f"system_{version}.txt"
    if not path.exists():
        raise FileNotFoundError(f"Prompt version not found: {path}")
    return path.read_text(encoding="utf-8")


def render_system_prompt(version: str, as_of_date: str) -> str:
    return _load_template(version).replace("[[AS_OF_DATE]]", as_of_date)


def prompt_path(version: str) -> Path:
    return PROMPTS_DIR / f"system_{version}.txt"
