"""Provider protocol and typed errors.

Errors carry safe messages only. Raw provider payloads are stored separately
for audit and are never written to application logs.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Protocol

from ..schemas import ExtractionResult


@dataclass(frozen=True)
class LLMUsage:
    model: str
    input_tokens: int = 0
    output_tokens: int = 0
    latency_ms: int = 0
    stop_reason: str | None = None
    response_format: str | None = None
    temperature_sent: float | None = None
    reasoning_effort: str | None = None


@dataclass(frozen=True)
class LLMResponse:
    parsed: ExtractionResult
    raw_output: str
    usage: LLMUsage


class LLMError(Exception):
    def __init__(
        self,
        safe_message: str,
        *,
        reason_code: str,
        raw_output: str = "",
        usage: LLMUsage | None = None,
        stop_reason: str | None = None,
    ) -> None:
        super().__init__(safe_message)
        self.safe_message = safe_message
        self.reason_code = reason_code
        self.raw_output = raw_output
        self.usage = usage
        self.stop_reason = stop_reason


class LLMOutputError(LLMError):
    """The provider responded, but the payload is empty/invalid/truncated."""


class LLMRefusalError(LLMError):
    """The provider refused or filtered the response."""


class LLMRequestError(LLMError):
    """The request failed before a usable response was received."""


class LLMProvider(Protocol):
    def extract(self, text: str, as_of_date: str) -> LLMResponse: ...
