"""Measure whisper.cpp English STT accuracy and latency on a fixed fixture set.

    .\\.venv\\Scripts\\python.exe scripts/evaluate_stt.py --model base.en
    .\\.venv\\Scripts\\python.exe scripts/evaluate_stt.py --model small.en

Speech fixtures are synthesized locally with Windows System.Speech, so no
external inference API is used. WER is measured against the exact utterance
given to the synthesizer; this evaluates the full TTS -> STT path and is not a
human-speech benchmark.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import math
import re
import struct
import subprocess
import tempfile
import wave
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import psutil

ROOT = Path(__file__).resolve().parents[1]
import sys

sys.path.insert(0, str(ROOT))

from backend.app import config  # noqa: E402
from backend.app.services.stt.whisper_cpp import WhisperCppSTTService  # noqa: E402

DATASET = ROOT / "fixtures" / "stt_eval.json"
SYNTHESIZER = ROOT / "scripts" / "synthesize_speech.ps1"
REPORT = ROOT / "reports" / "stt_evaluation.json"
_WORD = re.compile(r"[^a-z0-9'\s]+")


def normalize(text: str) -> list[str]:
    cleaned = _WORD.sub(" ", text.lower())
    return cleaned.split()


def word_error_rate(reference: str, hypothesis: str) -> float:
    ref = normalize(reference)
    hyp = normalize(hypothesis)
    if not ref:
        return 0.0 if not hyp else 1.0
    previous = list(range(len(hyp) + 1))
    for i, ref_word in enumerate(ref, start=1):
        current = [i]
        for j, hyp_word in enumerate(hyp, start=1):
            cost = 0 if ref_word == hyp_word else 1
            current.append(
                min(
                    current[j - 1] + 1,
                    previous[j] + 1,
                    previous[j - 1] + cost,
                )
            )
        previous = current
    return previous[-1] / len(ref)


def synthesize(text: str, voice: str, path: Path) -> None:
    subprocess.run(
        [
            "powershell.exe",
            "-NoProfile",
            "-ExecutionPolicy",
            "Bypass",
            "-File",
            str(SYNTHESIZER),
            "-Text",
            text,
            "-OutputPath",
            str(path),
            "-VoiceName",
            voice,
        ],
        check=True,
        capture_output=True,
        timeout=90,
    )


def read_pcm_wav(path: Path) -> tuple[bytes, int, int, int]:
    with wave.open(str(path), "rb") as wav:
        channels = wav.getnchannels()
        rate = wav.getframerate()
        width = wav.getsampwidth()
        frames = wav.readframes(wav.getnframes())
    return frames, channels, rate, width


def write_pcm_wav(path: Path, frames: bytes, channels: int, rate: int, width: int) -> None:
    with wave.open(str(path), "wb") as wav:
        wav.setnchannels(channels)
        wav.setsampwidth(width)
        wav.setframerate(rate)
        wav.writeframes(frames)


def add_noise(source: Path, target: Path, amplitude: int = 1200) -> None:
    frames, channels, rate, width = read_pcm_wav(source)
    if width != 2:
        raise ValueError("noise mixing requires 16-bit PCM")
    samples = list(struct.unpack(f"<{len(frames) // 2}h", frames))
    noisy = []
    for index, sample in enumerate(samples):
        noise = int(amplitude * math.sin(index * 12.9898) * math.cos(index * 78.233))
        noisy.append(max(-32768, min(32767, sample + noise)))
    write_pcm_wav(
        target,
        struct.pack(f"<{len(noisy)}h", *noisy),
        channels,
        rate,
        width,
    )


def make_silence(path: Path, seconds: float = 2.0) -> None:
    write_pcm_wav(path, b"\x00\x00" * 16_000 * int(seconds), 1, 16_000, 2)


def make_service(model_name: str, threads: int, settings: config.Settings) -> WhisperCppSTTService:
    return WhisperCppSTTService(
        config.resolve_project_path(settings.whisper_cli_path),
        config.resolve_project_path(
            f"third_party/whispercpp/models/ggml-{model_name}.bin"
        ),
        timeout_seconds=settings.whisper_timeout_seconds,
        threads=threads,
        max_bytes=settings.stt_max_upload_bytes,
        max_duration_seconds=settings.stt_max_duration_seconds,
        language="en",
    )


async def transcribe_file(service: WhisperCppSTTService, path: Path) -> dict[str, Any]:
    frames, _channels, rate, width = read_pcm_wav(path)
    duration = len(frames) // (width * rate) if width else 0
    psutil.cpu_percent(interval=None)
    before = psutil.Process().memory_info().rss / 1024 / 1024
    result = await service.transcribe(path.read_bytes())
    cpu = psutil.cpu_percent(interval=None)
    after = psutil.Process().memory_info().rss / 1024 / 1024
    return {
        "text": result.text,
        "audio_duration_seconds": round(duration, 3),
        "transcription_seconds": round(result.elapsed_ms / 1000, 3),
        "real_time_factor": result.real_time_factor,
        "cpu_percent_sample": cpu,
        "python_rss_mb_before": round(before, 1),
        "python_rss_mb_after": round(after, 1),
    }


async def evaluate_model(model_name: str, threads: int) -> dict[str, Any]:
    settings = config.Settings()
    service = make_service(model_name, threads, settings)
    health = await service.check_health()
    if not health.available:
        raise RuntimeError(f"{model_name} is unavailable: {health.detail}")

    dataset = json.loads(DATASET.read_text(encoding="utf-8"))
    cases: list[dict[str, Any]] = []
    with tempfile.TemporaryDirectory(prefix="nai-stt-eval-") as raw_tmp:
        temp_dir = Path(raw_tmp)
        for item in dataset:
            wav_path = temp_dir / f"{item['id']}.wav"
            synthesize(item["text"], item["voice"], wav_path)
            measurement = await transcribe_file(service, wav_path)
            cases.append(
                {
                    "id": item["id"],
                    "voice": item["voice"],
                    "reference": item["text"],
                    "hypothesis": measurement["text"],
                    "wer": round(word_error_rate(item["text"], measurement["text"]), 4),
                    **{key: value for key, value in measurement.items() if key != "text"},
                }
            )

        noise_source = temp_dir / f"{dataset[0]['id']}.wav"
        noisy_path = temp_dir / "noise.wav"
        add_noise(noise_source, noisy_path)
        noisy = await transcribe_file(service, noisy_path)

        silence_path = temp_dir / "silence.wav"
        make_silence(silence_path)
        silence = await transcribe_file(service, silence_path)

    wers = [case["wer"] for case in cases]
    rtf_values = [
        float(case["real_time_factor"])
        for case in cases
        if case["real_time_factor"] is not None
    ]
    return {
        "model": model_name,
        "health_detail": health.detail,
        "threads": threads,
        "cases": cases,
        "aggregate": {
            "case_count": len(cases),
            "mean_wer": round(sum(wers) / len(wers), 4),
            "word_error_rate_percent": round(100 * sum(wers) / len(wers), 2),
            "mean_real_time_factor": round(sum(rtf_values) / len(rtf_values), 3),
            "peak_cpu_percent_sample": max(
                float(case["cpu_percent_sample"]) for case in cases
            ),
            "peak_python_rss_mb": max(
                float(case["python_rss_mb_after"]) for case in cases
            ),
        },
        "noise_case": {
            "reference": dataset[0]["text"],
            "hypothesis": noisy["text"],
            "wer": round(word_error_rate(dataset[0]["text"], noisy["text"]), 4),
            "real_time_factor": noisy["real_time_factor"],
        },
        "silence_case": {
            "hypothesis": silence["text"],
            "hypothesis_characters": len(silence["text"].strip()),
            "real_time_factor": silence["real_time_factor"],
        },
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", action="append", choices=["base.en", "small.en"])
    parser.add_argument("--threads", type=int, default=4)
    args = parser.parse_args()
    models = args.model or ["base.en"]

    evaluated = []
    for model in models:
        evaluated.append(asyncio.run(evaluate_model(model, args.threads)))

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "runtime": {
            "engine": "whisper.cpp b5907 CPU Windows x64",
            "dataset": str(DATASET.relative_to(ROOT)),
            "synthesizer": "Windows System.Speech (local, en-US voices only)",
            "normalization": "lowercase, remove non-alphanumeric punctuation, split whitespace",
        },
        "models": evaluated,
        "limitations": [
            "Fixtures are synthesized en-US speech, not human accents; accent coverage is not verified.",
            "WER measures the local TTS -> STT path and cannot be compared directly with human-speech WER.",
            "CPU and Python RSS are sampled from this process; whisper.cpp model memory is memory-mapped.",
        ],
    }
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(json.dumps(report, indent=2), encoding="utf-8")
    for item in evaluated:
        aggregate = item["aggregate"]
        print(
            f"{item['model']}: WER={aggregate['word_error_rate_percent']}% "
            f"RTF={aggregate['mean_real_time_factor']} "
            f"cases={aggregate['case_count']}"
        )
    print(f"report={REPORT.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
