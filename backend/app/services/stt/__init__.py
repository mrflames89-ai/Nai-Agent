"""Local speech-to-text provider abstractions."""

from .base import STTService, STTServiceError, TranscriptionResult, TranscriptionHealth

__all__ = ["STTService", "STTServiceError", "TranscriptionResult", "TranscriptionHealth"]
