"""SESAME-03 local evidence script. Run inside .venv-sesame on a CUDA host.

    .\\.venv-sesame\\Scripts\\python.exe scripts/evaluate_sesame.py

It generates one short utterance locally, validates the WAV, and writes
reports/sesame_evaluation.json. The report is the only source of truth for the
service's generation gate. Raw audio is saved under git-ignored
reports/sesame_audio/; request text and tokens are never written to the report.
Nothing here calls an external inference API.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import time
import wave
import io
from datetime import datetime, timezone
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "nai-runtime"))

from text_to_speech.sesame.audio_output import is_wav, wav_rms  # noqa: E402
from text_to_speech.sesame.configuration import SesameConfig  # noqa: E402
from text_to_speech.sesame.engine import (  # noqa: E402
    build_context,
    load_generator,
    require_cuda,
    synthesize_wav,
)

DEFAULT_TEXT = "Hello, this is a local voice generation check."


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _pinned_commit() -> str | None:
    checkout = REPO_ROOT / "third_party" / "csm"
    try:
        return subprocess.check_output(
            ["git", "-C", str(checkout), "rev-parse", "HEAD"],
            text=True,
            stderr=subprocess.DEVNULL,
        ).strip()
    except (OSError, subprocess.CalledProcessError):
        return None


def _write_report(path: Path, report: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=REPO_ROOT / "reports" / "sesame_evaluation.json")
    parser.add_argument(
        "--audio-output",
        type=Path,
        default=REPO_ROOT / "reports" / "sesame_audio" / "evaluation.wav",
    )
    parser.add_argument("--text", default=DEFAULT_TEXT)
    parser.add_argument("--max-ms", type=int, default=10_000)
    args = parser.parse_args()

    config = SesameConfig()
    report: dict = {
        "generated_at": _utc_now(),
        "purpose": "SESAME-03 local generation evidence; no external inference API",
        "provider": "sesame",
        "model": config.model_checkpoint,
        "pinned_commit": _pinned_commit(),
        "expected_commit": config.pinned_commit,
        "audio_path": None,
        "audio_sha256": None,
        "text_sha256": hashlib.sha256(args.text.encode("utf-8")).hexdigest(),
        "generation_verified": False,
        "quality_listening_required": True,
        "capability_claimed": False,
        "generation_seconds": None,
        "real_time_factor": None,
        "blockers": [],
        "notes": [
            "A valid non-silent WAV proves local generation, not voice quality or language coverage.",
            "A human listening check is required before any quality claim.",
        ],
    }

    if report["pinned_commit"] != config.pinned_commit:
        report["blockers"].append(
            f"CSM checkout is {report['pinned_commit']}, expected {config.pinned_commit}"
        )

    wav: bytes | None = None
    try:
        report["device"] = require_cuda()
        generator = load_generator("cuda")
        context = build_context(generator)
        started = time.perf_counter()
        wav = synthesize_wav(
            generator, context, args.text, max_audio_length_ms=args.max_ms
        )
        report["generation_seconds"] = round(time.perf_counter() - started, 3)
    except Exception as exc:  # noqa: BLE001 - all failures become honest blockers
        report["blockers"].append(
            f"Generation failed: {type(exc).__name__}: {str(exc)[:300]}"
        )

    if wav is not None:
        try:
            if not is_wav(wav):
                raise ValueError("engine did not return a WAV")
            with wave.open(io.BytesIO(wav), "rb") as handle:
                duration = handle.getnframes() / handle.getframerate()
                sample_rate = handle.getframerate()
                channels = handle.getnchannels()
            rms = wav_rms(wav)
            if duration < 0.2:
                raise ValueError(f"audio too short: {duration:.3f}s")
            if rms < 50:
                raise ValueError(f"audio is effectively silent: RMS {rms:.1f}")
            args.audio_output.parent.mkdir(parents=True, exist_ok=True)
            args.audio_output.write_bytes(wav)
            try:
                report["audio_path"] = str(args.audio_output.relative_to(REPO_ROOT))
            except ValueError:
                report["audio_path"] = str(args.audio_output)
            report["audio_sha256"] = hashlib.sha256(wav).hexdigest()
            report["audio_duration_seconds"] = round(duration, 3)
            report["sample_rate"] = sample_rate
            report["channels"] = channels
            report["rms"] = round(rms, 2)
            if report["generation_seconds"]:
                report["real_time_factor"] = round(
                    report["generation_seconds"] / duration, 3
                )
            report["generation_verified"] = (
                report["pinned_commit"] == config.pinned_commit
                and not report["blockers"]
            )
        except Exception as exc:  # noqa: BLE001
            report["blockers"].append(f"Audio validation failed: {exc}")

    _write_report(args.output, report)
    print(json.dumps(report, indent=2))
    print(f"Report written to {args.output}")
    return 0 if report["generation_verified"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
