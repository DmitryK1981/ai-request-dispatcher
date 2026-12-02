"""Provider factory: mock for offline tests/demo, ProxyAPI for live runs."""

from __future__ import annotations

from ..config import Settings
from .base import LLMProvider


def build_provider(settings: Settings) -> LLMProvider:
    if settings.effective_mode == "mock":
        from .mock import MockProvider

        return MockProvider()

    from .proxyapi import ProxyAPIProvider

    return ProxyAPIProvider(settings)
