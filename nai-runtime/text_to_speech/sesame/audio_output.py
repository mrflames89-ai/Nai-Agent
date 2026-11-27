"""Audio utilities that do not require a working Sesame engine."""

from __future__ import annotations

import array
import io
import math
import os
import tempfile
import wave
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator


def is_wav(data: bytes) -> bool:
    return len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WAVE"


def wav_duration_seconds(data: bytes) -> float:
    """Return WAV duration. Raises ValueError for non-WAV or malformed data."""

    if not is_wav(data):
        raise ValueError("data is not a WAV file")
    with wave.open(io.BytesIO(data), "rb") as wav:
        frames = wav.getnframes()
        rate = wav.getframerate()
        if rate <= 0:
            raise ValueError("invalid sample rate in WAV header")
        return frames / rate


def wav_rms(data: bytes) -> float:
    """Return the RMS amplitude of a 16-bit mono WAV, for non-silence checks."""

    if not is_wav(data):
        raise ValueError("data is not a WAV file")
    with wave.open(io.BytesIO(data), "rb") as wav:
        if wav.getsampwidth() != 2 or wav.getnchannels() != 1:
            raise ValueError("expected 16-bit mono PCM WAV")
        frames = wav.readframes(wav.getnframes())
    samples = array.array("h")
    samples.frombytes(frames)
    if not samples:
        return 0.0
    return math.sqrt(sum(sample * sample for sample in samples) / len(samples))


@contextmanager
def temporary_wav(data: bytes, *, suffix: str = ".wav") -> Iterator[Path]:
    """Write generated audio to a temporary file and always remove it."""

    if not is_wav(data):
        raise ValueError("refusing to write non-WAV data to a .wav file")
    fd, raw_path = tempfile.mkstemp(suffix=suffix, prefix="nai-speech-")
    path = Path(raw_path)
    try:
        with os.fdopen(fd, "wb") as handle:
            handle.write(data)
        yield path
    finally:
        path.unlink(missing_ok=True)
