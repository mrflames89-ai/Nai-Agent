"""Tests for runtime-neutral TTS helpers (no model required)."""

from __future__ import annotations

import io
import sys
import wave
from pathlib import Path

import pytest

RUNTIME_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RUNTIME_DIR))

from text_to_speech.sesame.audio_output import (  # noqa: E402
    is_wav,
    temporary_wav,
    wav_duration_seconds,
)
from text_to_speech.base import chunk_text  # noqa: E402
from text_to_speech.sesame.adapter import SesameAdapter  # noqa: E402
from text_to_speech.sesame.exceptions import SesameNotVerifiedError  # noqa: E402


def _wav_bytes(duration_seconds: float = 0.5, rate: int = 24_000) -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(rate)
        wav.writeframes(b"\x00\x00" * int(rate * duration_seconds))
    return buffer.getvalue()


def test_chunk_text_splits_long_text_without_empty_chunks() -> None:
    chunks = chunk_text("word " * 500, max_chars=80)
    assert chunks
    assert all(0 < len(chunk) <= 80 for chunk in chunks)


def test_chunk_text_handles_empty_and_long_token() -> None:
    assert chunk_text("   ") == ()
    assert chunk_text("a" * 100, max_chars=10) == ("a" * 10,) * 10


def test_wav_helpers_and_cleanup() -> None:
    data = _wav_bytes()
    assert is_wav(data)
    assert wav_duration_seconds(data) == pytest.approx(0.5)
    with temporary_wav(data) as path:
        assert path.exists()
        assert path.read_bytes() == data
    assert not path.exists()


def test_sesame_adapter_reports_unverified_state() -> None:
    import asyncio

    adapter = SesameAdapter()
    health = asyncio.run(adapter.check_health())
    assert health.available is False
    assert health.status == "not_verified"
    with pytest.raises(SesameNotVerifiedError):
        asyncio.run(adapter.generate_speech("Hello"))
