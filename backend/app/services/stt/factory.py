"""Builds the configured local speech-to-text provider."""

from __future__ import annotations

from ... import config
from .base import STTService, STTServiceError, TranscriptionHealth
from .mock import MockSTTService
from .whisper_cpp import WhisperCppSTTService


class DisabledSTTService(STTService):
    provider_name = "none"

    async def transcribe(self, audio: bytes, *, language: str = "en") -> None:
        raise STTServiceError("Speech recognition is disabled on this server")

    async def check_health(self) -> TranscriptionHealth:
        return TranscriptionHealth(
            available=False,
            detail="Speech recognition is disabled (NAI_STT_PROVIDER=none).",
            provider=self.provider_name,
        )


def create_stt_service(settings: config.Settings) -> STTService:
    if settings.stt_provider == "whisper_cpp":
        return WhisperCppSTTService(
            config.resolve_project_path(settings.whisper_cli_path),
            config.resolve_project_path(settings.whisper_model_path),
            timeout_seconds=settings.whisper_timeout_seconds,
            threads=settings.whisper_threads,
            max_bytes=settings.stt_max_upload_bytes,
            max_duration_seconds=settings.stt_max_duration_seconds,
            language=settings.stt_language,
        )
    if settings.stt_provider == "mock":
        return MockSTTService(
            max_bytes=settings.stt_max_upload_bytes,
            max_duration_seconds=settings.stt_max_duration_seconds,
        )
    return DisabledSTTService()
