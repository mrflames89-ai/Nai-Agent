"""whisper.cpp adapter. The executable is local, server-side, and never exposed."""

from __future__ import annotations

import asyncio
import tempfile
import time
from collections.abc import Awaitable, Callable
from pathlib import Path

from .audio import validate_pcm_wav
from .base import STTService, STTServiceError, TranscriptionHealth, TranscriptionResult

Runner = Callable[[list[str], float], Awaitable[tuple[int, str, str]]]


class WhisperCppSTTService(STTService):
    provider_name = "whisper_cpp"

    def __init__(
        self,
        cli_path: Path,
        model_path: Path,
        *,
        timeout_seconds: float,
        threads: int,
        max_bytes: int,
        max_duration_seconds: float,
        language: str = "en",
        runner: Runner | None = None,
    ) -> None:
        if timeout_seconds <= 0 or threads <= 0:
            raise ValueError("timeout_seconds and threads must be positive")
        self.cli_path = Path(cli_path)
        self.model_path = Path(model_path)
        self.timeout_seconds = timeout_seconds
        self.threads = threads
        self.max_bytes = max_bytes
        self.max_duration_seconds = max_duration_seconds
        self.language = language
        self._runner = runner or self._run_cli

    @property
    def model_name(self) -> str:
        return self.model_path.stem.removeprefix("ggml-")

    def _build_command(
        self, wav_path: Path, output_prefix: Path, language: str
    ) -> list[str]:
        return [
            str(self.cli_path),
            "-m",
            str(self.model_path),
            "-f",
            str(wav_path),
            "-l",
            language,
            "-t",
            str(self.threads),
            "-otxt",
            "-of",
            str(output_prefix),
        ]

    async def _run_cli(self, command: list[str], timeout_seconds: float) -> tuple[int, str, str]:
        try:
            process = await asyncio.create_subprocess_exec(
                *command,
                cwd=str(self.cli_path.parent),
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
        except OSError as exc:
            raise STTServiceError("Could not start the local whisper.cpp executable") from exc
        try:
            stdout_bytes, stderr_bytes = await asyncio.wait_for(
                process.communicate(), timeout=timeout_seconds
            )
        except TimeoutError as exc:
            process.kill()
            await process.communicate()
            raise STTServiceError(
                f"Local transcription timed out after {timeout_seconds:g}s"
            ) from exc
        return (
            process.returncode if process.returncode is not None else -1,
            stdout_bytes.decode("utf-8", errors="replace")[:8192],
            stderr_bytes.decode("utf-8", errors="replace")[:8192],
        )

    @staticmethod
    def _transcript_from_stdout(stdout: str) -> str:
        lines = []
        for raw in stdout.splitlines():
            line = raw.strip()
            if not line:
                continue
            if line.startswith("["):
                # whisper.cpp prints "[start --> end] text" on one line.
                closing = line.find("]")
                if closing == -1:
                    continue
                line = line[closing + 1 :].strip()
            if line:
                lines.append(line)
        return " ".join(lines).strip()

    async def transcribe(self, audio: bytes, *, language: str | None = None) -> TranscriptionResult:
        started = time.perf_counter()
        validated = validate_pcm_wav(
            audio,
            max_bytes=self.max_bytes,
            max_duration_seconds=self.max_duration_seconds,
        )
        return await self._transcribe_validated(
            validated.data, validated.duration_seconds, language or self.language, started
        )

    async def _transcribe_validated(
        self,
        data: bytes,
        duration_seconds: float,
        language: str,
        started: float,
    ) -> TranscriptionResult:
        with tempfile.TemporaryDirectory(prefix="nai-stt-") as raw_dir:
            directory = Path(raw_dir)
            wav_path = directory / "input.wav"
            output_prefix = directory / "transcript"
            wav_path.write_bytes(data)
            command = self._build_command(wav_path, output_prefix, language)
            return_code, stdout, stderr = await self._runner(command, self.timeout_seconds)
            if return_code != 0:
                snippet = " ".join(stderr.split())[:300] or "no stderr output"
                raise STTServiceError(f"Local transcription failed: {snippet}")
            output_path = output_prefix.with_suffix(".txt")
            text = ""
            if output_path.is_file():
                text = output_path.read_text(encoding="utf-8", errors="replace").strip()
            if not text:
                text = self._transcript_from_stdout(stdout)
        return TranscriptionResult(
            text=text,
            provider=self.provider_name,
            model=self.model_name,
            language=language,
            audio_duration_seconds=duration_seconds,
            elapsed_ms=(time.perf_counter() - started) * 1000,
            metadata={"threads": self.threads, "engine": "whisper.cpp b5907"},
        )

    async def check_health(self) -> TranscriptionHealth:
        if not self.cli_path.is_file():
            return TranscriptionHealth(
                available=False,
                detail=f"whisper.cpp executable not found at {self.cli_path}",
                model=self.model_name,
                provider=self.provider_name,
            )
        if not self.model_path.is_file():
            return TranscriptionHealth(
                available=False,
                detail=f"Whisper model not found at {self.model_path}",
                model=self.model_name,
                provider=self.provider_name,
            )
        try:
            return_code, stdout, _ = await self._runner(
                [str(self.cli_path), "--version"], 5.0
            )
        except (STTServiceError, OSError) as exc:
            return TranscriptionHealth(
                available=False,
                detail=str(exc),
                model=self.model_name,
                provider=self.provider_name,
            )
        detail = " ".join(stdout.split())[:200] or "whisper.cpp is present"
        return TranscriptionHealth(
            available=return_code == 0,
            detail=detail if return_code == 0 else f"whisper.cpp version check exited {return_code}",
            model=self.model_name,
            provider=self.provider_name,
        )
