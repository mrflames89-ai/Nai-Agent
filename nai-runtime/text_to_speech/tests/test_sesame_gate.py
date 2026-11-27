"""Tests for the fail-closed Sesame generation gate and WAV helpers.

These tests need no CUDA device, model weights, or audio generation.
"""

from __future__ import annotations

import io
import json
import math
import struct
import sys
import wave
from pathlib import Path

RUNTIME_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RUNTIME_DIR))

from text_to_speech.sesame.audio_output import (  # noqa: E402
    is_wav,
    wav_duration_seconds,
    wav_rms,
)
from text_to_speech.sesame.gate import generation_gate  # noqa: E402

COMMIT = "daed31e6d42cf71873999075de204fa37d2acec3"


def _valid_report() -> dict:
    return {
        "pinned_commit": COMMIT,
        "generation_verified": True,
        "audio_sha256": "a" * 64,
    }


def _write(tmp_path, report: dict):
    path = tmp_path / "sesame_evaluation.json"
    path.write_text(json.dumps(report), encoding="utf-8")
    return path


def test_gate_fails_when_evidence_missing(tmp_path) -> None:
    allowed, detail = generation_gate(tmp_path / "missing.json", COMMIT)
    assert allowed is False
    assert "No SESAME-03 evidence" in detail


def test_gate_fails_on_invalid_json(tmp_path) -> None:
    path = tmp_path / "bad.json"
    path.write_text("{not json", encoding="utf-8")
    assert generation_gate(path, COMMIT)[0] is False


def test_gate_fails_on_commit_mismatch(tmp_path) -> None:
    report = _valid_report()
    report["pinned_commit"] = "wrong-commit"
    assert generation_gate(_write(tmp_path, report), COMMIT)[0] is False


def test_gate_fails_when_generation_not_verified(tmp_path) -> None:
    report = _valid_report()
    report["generation_verified"] = False
    assert generation_gate(_write(tmp_path, report), COMMIT)[0] is False


def test_gate_fails_without_audio_hash(tmp_path) -> None:
    report = _valid_report()
    report.pop("audio_sha256")
    assert generation_gate(_write(tmp_path, report), COMMIT)[0] is False


def test_gate_allows_real_local_evidence(tmp_path) -> None:
    allowed, detail = generation_gate(_write(tmp_path, _valid_report()), COMMIT)
    assert allowed is True
    assert "allowed" in detail


def test_wav_helpers_detect_silence_and_duration() -> None:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(24_000)
        samples = b"".join(struct.pack("<h", int(1000 * math.sin(i / 10))) for i in range(2400))
        wav.writeframes(samples)
    data = buffer.getvalue()
    assert is_wav(data)
    assert round(wav_duration_seconds(data), 2) == 0.1
    assert wav_rms(data) > 0

    silent_buffer = io.BytesIO()
    with wave.open(silent_buffer, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(24_000)
        wav.writeframes(b"\x00" * 4800)
    assert wav_rms(silent_buffer.getvalue()) == 0.0
