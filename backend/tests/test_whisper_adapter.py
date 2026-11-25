"""Unit tests for the whisper.cpp adapter without invoking a real model."""

from __future__ import annotations

import asyncio
import io
import math
import struct
import wave
from pathlib import Path

import pytest

from backend.app.services.stt.base import STTServiceError
from backend.app.services.stt.whisper_cpp import WhisperCppSTTService


def make_wav(seconds: float = 0.2) -> bytes:
    rate = 16_000
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(rate)
        frames = b"".join(
            struct.pack("<h", int(1000 * math.sin(index / 10))) for index in range(int(seconds * rate))
        )
        wav.writeframes(frames)
    return buffer.getvalue()


def build_service(runner) -> WhisperCppSTTService:
    return WhisperCppSTTService(
        Path("C:/fake/whisper-cli.exe"),
        Path("C:/fake/models/ggml-base.en.bin"),
        timeout_seconds=5,
        threads=2,
        max_bytes=1024 * 1024,
        max_duration_seconds=10,
        runner=runner,
    )


def test_command_uses_local_paths_english_and_text_output() -> None:
    service = build_service(lambda *_: asyncio.sleep(0))
    command = service._build_command(
        Path("C:/tmp/input.wav"), Path("C:/tmp/transcript"), "en"
    )
    assert command[0].endswith("whisper-cli.exe")
    assert command[1] == "-m"
    assert command[2].endswith("ggml-base.en.bin")
    assert "-l" in command and command[command.index("-l") + 1] == "en"
    assert "-otxt" in command
    assert command[-1].endswith("transcript")
    assert service.model_name == "base.en"


def test_transcribe_reads_written_text_file() -> None:
    async def runner(command: list[str], timeout: float) -> tuple[int, str, str]:
        prefix = Path(command[command.index("-of") + 1])
        prefix.with_suffix(".txt").write_text("  hello NAI  ", encoding="utf-8")
        return 0, "", ""

    result = asyncio.run(build_service(runner).transcribe(make_wav()))
    assert result.text == "hello NAI"
    assert result.provider == "whisper_cpp"
    assert result.model == "base.en"
    assert result.elapsed_ms > 0
    assert result.real_time_factor is not None


def test_transcribe_reports_nonzero_exit() -> None:
    async def runner(command: list[str], timeout: float) -> tuple[int, str, str]:
        return 1, "", "model file is corrupt"

    with pytest.raises(STTServiceError, match="model file is corrupt"):
        asyncio.run(build_service(runner).transcribe(make_wav()))


def test_transcribe_falls_back_to_stdout() -> None:
    async def runner(command: list[str], timeout: float) -> tuple[int, str, str]:
        return 0, "[00:00:00.000 --> 00:00:02.000]   fallback transcript\n", ""

    result = asyncio.run(build_service(runner).transcribe(make_wav()))
    assert result.text == "fallback transcript"


def test_health_requires_executable_and_model() -> None:
    async def runner(command: list[str], timeout: float) -> tuple[int, str, str]:
        return 0, "whisper.cpp version", ""

    missing_cli = build_service(runner)
    assert asyncio.run(missing_cli.check_health()).available is False

    service = WhisperCppSTTService(
        Path(__file__).resolve(),
        Path("C:/fake/models/ggml-base.en.bin"),
        timeout_seconds=5,
        threads=2,
        max_bytes=1024,
        max_duration_seconds=10,
        runner=runner,
    )
    assert asyncio.run(service.check_health()).available is False
