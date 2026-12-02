"""Blocking ProxyAPI spike.

Run from the project root:
    .venv/Scripts/python.exe scripts/spike_proxyapi.py

Checks the live key, model id, strict JSON schema, temperature and token usage.
The API key is read from .env and is never printed.
"""

from __future__ import annotations

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

from app.cli import check_api  # noqa: E402


def main() -> int:
    print("ProxyAPI live spike")
    print("-------------------")
    return check_api()


if __name__ == "__main__":
    raise SystemExit(main())
