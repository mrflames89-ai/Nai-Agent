"""Audio upload validation shared by all speech providers.

Raw audio is never persisted. Incoming uploads must be 16-bit PCM WAV with a
real RIFF/WAVE header, a bounded duration, and a bounded byte size.
"""

from __future__ import annotations

import io
import struct
import wave
from dataclasses import dataclass

from .base import STTServiceError

ALLOWED_WAV_CONTENT_TYPES = frozenset(
    {"audio/wav", "audio/x-wav", "audio/wave", "audio/vnd.wave"}
)


@dataclass(frozen=True, slots=True)
class ValidatedAudio:
    data: bytes
    duration_seconds: float
    sample_rate: int
    channels: int
    sample_width: int


def validate_pcm_wav(
    data: bytes,
    *,
    max_bytes: int,
    max_duration_seconds: float,
) -> ValidatedAudio:
    if not data:
        raise STTServiceError("Audio upload is empty")
    if len(data) > max_bytes:
        raise STTServiceError("Audio upload exceeds the size limit")
    if data[:4] != b"RIFF" or data[8:12] != b"WAVE":
        raise STTServiceError("Audio must be a PCM WAV file")
    if len(data) < 12:
        raise STTServiceError("Audio WAV header is truncated")
    declared_size = struct.unpack_from("<I", data, 4)[0]
    if declared_size + 8 != len(data):
        raise STTServiceError("Audio WAV data is truncated or has trailing bytes")
    try:
        with wave.open(io.BytesIO(data), "rb") as wav:
            channels = wav.getnchannels()
            sample_width = wav.getsampwidth()
            sample_rate = wav.getframerate()
            frames = wav.getnframes()
            compression = wav.getcomptype()
    except (EOFError, wave.Error, ValueError) as exc:
        raise STTServiceError("Audio WAV header is malformed") from exc

    if compression != "NONE" or sample_width != 2:
        raise STTServiceError("Audio must be uncompressed 16-bit PCM WAV")
    if channels not in (1, 2):
        raise STTServiceError("Audio must be mono or stereo")
    if not 8_000 <= sample_rate <= 48_000:
        raise STTServiceError("Audio sample rate must be between 8 kHz and 48 kHz")
    if frames <= 0:
        raise STTServiceError("Audio contains no samples")
    duration = frames / sample_rate
    if duration > max_duration_seconds:
        raise STTServiceError(
            f"Audio exceeds the {max_duration_seconds:g}s recording limit"
        )
    return ValidatedAudio(
        data=data,
        duration_seconds=round(duration, 3),
        sample_rate=sample_rate,
        channels=channels,
        sample_width=sample_width,
    )
