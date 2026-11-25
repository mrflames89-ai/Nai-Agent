"""Runtime-neutral speech-to-text contract for the NAI gateway."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


class STTServiceError(Exception):
    """Speech provider validation, availability, or transcription failure."""


@dataclass(frozen=True, slots=True)
class TranscriptionResult:
    text: str
    provider: str
    model: str
    language: str
    audio_duration_seconds: float
    elapsed_ms: float
    metadata: dict[str, Any] = field(default_factory=dict)

    @property
    def real_time_factor(self) -> float | None:
        if self.audio_duration_seconds <= 0:
            return None
        return round(self.elapsed_ms / 1000 / self.audio_duration_seconds, 3)


@dataclass(frozen=True, slots=True)
class TranscriptionHealth:
    available: bool
    detail: str
    model: str | None = None
    provider: str | None = None


class STTService:
    @property
    def provider_name(self) -> str:
        raise NotImplementedError

    async def transcribe(self, audio: bytes, *, language: str = "en") -> TranscriptionResult:
        raise NotImplementedError

    async def check_health(self) -> TranscriptionHealth:
        raise NotImplementedError

    async def aclose(self) -> None:
        return None
