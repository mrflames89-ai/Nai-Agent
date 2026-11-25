"""Deterministic speech provider for automated tests only.

A mock transcription is never evidence of real speech recognition and is
rejected by the production configuration guard.
"""

from __future__ import annotations

from .base import STTService, TranscriptionHealth, TranscriptionResult
from .audio import validate_pcm_wav


class MockSTTService(STTService):
    provider_name = "mock"

    def __init__(self, *, max_bytes: int, max_duration_seconds: float) -> None:
        self.max_bytes = max_bytes
        self.max_duration_seconds = max_duration_seconds

    async def transcribe(self, audio: bytes, *, language: str = "en") -> TranscriptionResult:
        validated = validate_pcm_wav(
            audio, max_bytes=self.max_bytes, max_duration_seconds=self.max_duration_seconds
        )
        return TranscriptionResult(
            text="NAI OFFLINE TRANSCRIPTION TEST",
            provider=self.provider_name,
            model="offline-test",
            language=language,
            audio_duration_seconds=validated.duration_seconds,
            elapsed_ms=1.0,
            metadata={"mock": True},
        )

    async def check_health(self) -> TranscriptionHealth:
        return TranscriptionHealth(
            available=True,
            detail="Deterministic offline test provider; not real speech recognition.",
            model="offline-test",
            provider=self.provider_name,
        )
