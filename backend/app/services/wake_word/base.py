"""Runtime-neutral wake-word contract for the NAI gateway.

The gateway depends only on this interface. A provider must never report a
positive detection, a confidence score, or a false-alarm rate unless real
local audio and a real detector were evaluated. The Phase 6 providers below
all fail closed.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


class WakeWordServiceError(Exception):
    """Wake-word provider validation or availability failure."""


@dataclass(frozen=True, slots=True)
class WakeWordEvaluationResult:
    """Metadata-only result; never contains audio or a fabricated detection."""

    provider: str
    model: str | None
    phrase: str
    status: str
    available: bool
    detected: bool
    confidence: float | None
    detail: str
    audio_duration_seconds: float
    sample_rate: int
    channels: int
    elapsed_ms: float
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class WakeWordHealth:
    provider: str
    available: bool
    status: str
    detail: str
    model: str | None = None
    phrase: str | None = None
    activation_tested: bool = False
    false_alarm_rate_measured: bool = False


class WakeWordService:
    @property
    def provider_name(self) -> str:
        raise NotImplementedError

    async def evaluate(
        self, audio: bytes, *, phrase: str | None = None
    ) -> WakeWordEvaluationResult:
        raise NotImplementedError

    async def check_health(self) -> WakeWordHealth:
        raise NotImplementedError
