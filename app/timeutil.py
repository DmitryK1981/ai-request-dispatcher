"""Single clock for consistent Moscow timestamps."""

from __future__ import annotations

from datetime import datetime
from zoneinfo import ZoneInfo

MOSCOW = ZoneInfo("Europe/Moscow")


def now_moscow() -> str:
    return datetime.now(MOSCOW).isoformat(timespec="seconds")
