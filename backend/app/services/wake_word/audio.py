"""Wake-word audio validation, reusing the proven STT WAV checks.

Raw audio is never persisted. The same 16-bit PCM WAV rules are applied so a
blocked or mock provider cannot be bypassed with malformed input.
"""

from __future__ import annotations

from ..stt.audio import ValidatedAudio, validate_pcm_wav
from ..stt.base import STTServiceError
from .base import WakeWordServiceError


def validate_wake_word_audio(
    data: bytes, *, max_bytes: int, max_duration_seconds: float
) -> ValidatedAudio:
    try:
        return validate_pcm_wav(
            data,
            max_bytes=max_bytes,
            max_duration_seconds=max_duration_seconds,
        )
    except STTServiceError as exc:
        raise WakeWordServiceError(str(exc)) from exc
