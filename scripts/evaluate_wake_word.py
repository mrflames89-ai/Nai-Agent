"""Local, evidence-first wake-word model evaluation.

This script evaluates a pinned local ONNX model against local positive and
negative PCM WAV sets. It never downloads a model, installs packages, opens a
microphone, sends audio externally, or persists audio. Run it with the isolated
wake-word interpreter created by ``scripts/setup_wakeword.ps1``.

Example (no model/audio is included in this repository):

    .venv-wakeword\\Scripts\\python.exe scripts/evaluate_wake_word.py \\
        --model-path data/models/openwakeword/hey_nai.onnx \\
        --expected-sha256 <pinned-sha256> \\
        --positive-dir data/evaluation/wake_word/positive \\
        --negative-dir data/evaluation/wake_word/negative \\
        --output reports/wake_word_evaluation.json

A result is not a capability claim unless the model hash matches, both sets are
non-empty, every clip is valid 16 kHz/16-bit mono PCM WAV, and inference runs
without error. Publisher model-card scores are never adopted as local results.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import statistics
import time
import wave
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "reports" / "wake_word_evaluation.json"
FRAME_SAMPLES = 1280  # 80 ms at 16 kHz, as required by openWakeWord.
TARGET_SAMPLE_RATE = 16_000


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _list_wavs(directory: Path) -> list[Path]:
    return sorted(p for p in directory.rglob("*.wav") if p.is_file())


def _read_pcm16_mono(path: Path) -> tuple[bytes, float]:
    with wave.open(str(path), "rb") as handle:
        channels = handle.getnchannels()
        sample_width = handle.getsampwidth()
        rate = handle.getframerate()
        frames = handle.getnframes()
        if channels != 1:
            raise ValueError(f"{path.name}: expected 1 channel, got {channels}")
        if sample_width != 2:
            raise ValueError(f"{path.name}: expected 16-bit samples, got {sample_width * 8}-bit")
        if rate != TARGET_SAMPLE_RATE:
            raise ValueError(f"{path.name}: expected {TARGET_SAMPLE_RATE} Hz, got {rate} Hz")
        if frames <= 0:
            raise ValueError(f"{path.name}: empty WAV")
        return handle.readframes(frames), frames / rate


def _wilson_interval(successes: int, total: int, z: float = 1.96) -> list[float]:
    if total == 0:
        return [0.0, 0.0]
    p = successes / total
    denominator = 1 + z * z / total
    centre = (p + z * z / (2 * total)) / denominator
    margin = z * math.sqrt((p * (1 - p) + z * z / (4 * total)) / total) / denominator
    return [max(0.0, centre - margin), min(1.0, centre + margin)]


def _evaluate_clip(model: Any, model_key: str, pcm: bytes, threshold: float) -> dict[str, Any]:
    import numpy as np

    samples = np.frombuffer(pcm, dtype="<i2")
    scores: list[float] = []
    frame_times: list[float] = []
    for offset in range(0, len(samples), FRAME_SAMPLES):
        frame = samples[offset : offset + FRAME_SAMPLES]
        if len(frame) < FRAME_SAMPLES:
            break
        started = time.perf_counter()
        prediction = model.predict(frame)
        frame_times.append((time.perf_counter() - started) * 1000)
        score = prediction.get(model_key)
        if score is None:
            candidates = [v for k, v in prediction.items() if not str(k).startswith("is_")]
            if not candidates:
                raise ValueError("openWakeWord returned no model score")
            score = candidates[0]
        scores.append(float(score))

    if not scores:
        raise ValueError("clip is shorter than one 80 ms frame")
    max_score = max(scores)
    return {
        "detected": max_score >= threshold,
        "max_score": max_score,
        "mean_score": statistics.fmean(scores),
        "frames": len(scores),
        "mean_frame_ms": statistics.fmean(frame_times),
        "max_frame_ms": max(frame_times),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-path", required=True, type=Path)
    parser.add_argument("--expected-sha256", required=True, help="Pinned model SHA-256")
    parser.add_argument("--positive-dir", required=True, type=Path)
    parser.add_argument("--negative-dir", required=True, type=Path)
    parser.add_argument("--threshold", type=float, default=0.5)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args(argv)

    report: dict[str, Any] = {
        "generated_at": _utc_now(),
        "purpose": (
            "Local wake-word measurement only. No model download, install, microphone "
            "capture, external inference, or audio persistence occurred."
        ),
        "model": {
            "path": str(args.model_path),
            "expected_sha256": args.expected_sha256.lower(),
            "actual_sha256": None,
            "hash_verified": False,
        },
        "configuration": {
            "threshold": args.threshold,
            "sample_rate": TARGET_SAMPLE_RATE,
            "frame_samples": FRAME_SAMPLES,
            "inference_framework": "onnx",
        },
        "activation_tested": False,
        "false_alarm_rate_measured": False,
        "measurement_complete": False,
        "capability_claimed": False,
        "blockers": [],
    }

    def fail(message: str) -> int:
        report["blockers"].append(message)
        output = args.output if args.output.is_absolute() else ROOT / args.output
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
        print(f"measurement_complete=false blockers={len(report['blockers'])}")
        print(f"report={output}")
        return 2

    if not 0 < args.threshold <= 1:
        return fail("threshold must be between 0 and 1")
    model_path = args.model_path if args.model_path.is_absolute() else ROOT / args.model_path
    if not model_path.is_file():
        return fail("model file is missing")
    actual_hash = _sha256(model_path)
    report["model"]["actual_sha256"] = actual_hash
    if actual_hash != args.expected_sha256.lower():
        return fail("model SHA-256 does not match the pinned value")

    report["model"]["hash_verified"] = True
    positive_dir = args.positive_dir if args.positive_dir.is_absolute() else ROOT / args.positive_dir
    negative_dir = args.negative_dir if args.negative_dir.is_absolute() else ROOT / args.negative_dir
    positive_files = _list_wavs(positive_dir)
    negative_files = _list_wavs(negative_dir)
    if not positive_files:
        return fail("no positive WAV files were found")
    if not negative_files:
        return fail("no negative WAV files were found")

    try:
        from openwakeword.model import Model
    except Exception as exc:  # import errors must be reported, never hidden
        return fail(f"openWakeWord import failed: {type(exc).__name__}: {exc}")

    try:
        model = Model(
            wakeword_models=[str(model_path)],
            inference_framework="onnx",
            enable_speex_noise_suppression=False,
            vad_threshold=0,
        )
    except Exception as exc:
        return fail(f"model load failed: {type(exc).__name__}: {exc}")

    model_key = model_path.stem
    clips: dict[str, list[dict[str, Any]]] = {"positive": [], "negative": []}
    frame_times: list[float] = []
    for label, files in (("positive", positive_files), ("negative", negative_files)):
        for path in files:
            try:
                pcm, duration = _read_pcm16_mono(path)
                result = _evaluate_clip(model, model_key, pcm, args.threshold)
            except Exception as exc:
                return fail(f"clip {label}/{path.name} failed: {type(exc).__name__}: {exc}")
            clips[label].append(
                {
                    "name": path.name,
                    "sha256": _sha256(path),
                    "duration_seconds": round(duration, 4),
                    "detected": result["detected"],
                    "max_score": round(result["max_score"], 6),
                    "mean_score": round(result["mean_score"], 6),
                    "frames": result["frames"],
                    "mean_frame_ms": round(result["mean_frame_ms"], 3),
                    "max_frame_ms": round(result["max_frame_ms"], 3),
                }
            )
            frame_times.append(result["mean_frame_ms"])

    positive_detections = sum(1 for item in clips["positive"] if item["detected"])
    negative_detections = sum(1 for item in clips["negative"] if item["detected"])
    negative_hours = sum(item["duration_seconds"] for item in clips["negative"]) / 3600
    if negative_hours <= 0:
        return fail("negative audio duration is zero")

    report.update(
        {
            "activation_tested": True,
            "false_alarm_rate_measured": True,
            "measurement_complete": True,
            "capability_claimed": False,
            "metrics": {
                "positive_clips": len(clips["positive"]),
                "positive_detections": positive_detections,
                "activation_rate": positive_detections / len(clips["positive"]),
                "activation_rate_wilson95": _wilson_interval(
                    positive_detections, len(clips["positive"])
                ),
                "negative_clips": len(clips["negative"]),
                "negative_detections": negative_detections,
                "false_activation_rate": negative_detections / len(clips["negative"]),
                "negative_hours": round(negative_hours, 6),
                "false_activations_per_hour": negative_detections / negative_hours,
                "mean_frame_ms": round(statistics.fmean(frame_times), 3),
                "p95_frame_ms": round(
                    sorted(frame_times)[min(len(frame_times) - 1, math.ceil(0.95 * len(frame_times)) - 1)],
                    3,
                ),
            },
            "clips": clips,
            "notes": [
                "Metrics are local measurements only; human review and acceptance gates still apply.",
                "Synthetic audio cannot establish real-world activation or false-alarm performance.",
                "No audio was persisted or sent to any external service.",
            ],
        }
    )

    output = args.output if args.output.is_absolute() else ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    metrics = report["metrics"]
    print(
        "measurement_complete=true "
        f"activation_rate={metrics['activation_rate']:.4f} "
        f"false_activations_per_hour={metrics['false_activations_per_hour']:.4f}"
    )
    print(f"report={output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
