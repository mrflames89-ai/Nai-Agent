"""Non-generating Phase 6 wake-word readiness diagnostic.

This script inspects configuration and installed packages only. It never
installs dependencies, downloads models, opens a microphone, evaluates audio,
or reports an activation/false-alarm result. It exists so blockers are explicit
and no wake-word capability is claimed without evidence.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "reports" / "wake_word_readiness.json"
DEFAULT_MODEL_PATH = "data/models/openwakeword/hey_nai.onnx"


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _resolve(value: str) -> Path:
    path = Path(value).expanduser()
    return path if path.is_absolute() else (ROOT / path).resolve()


def build_report(env: Mapping[str, str] | None = None) -> dict[str, Any]:
    """Build an honest readiness report without touching a model runtime."""

    environment: Mapping[str, str] = os.environ if env is None else env
    provider = environment.get("NAI_WAKE_WORD_PROVIDER", "none")
    model_value = environment.get("NAI_WAKE_WORD_MODEL_PATH", DEFAULT_MODEL_PATH)
    model_path = _resolve(model_value)

    try:
        openwakeword_installed = importlib.util.find_spec("openwakeword") is not None
        onnxruntime_installed = importlib.util.find_spec("onnxruntime") is not None
    except (ImportError, ValueError):
        openwakeword_installed = False
        onnxruntime_installed = False

    model_present = model_path.is_file()
    python_version = f"{sys.version_info[0]}.{sys.version_info[1]}.{sys.version_info[2]}"

    blockers: list[str] = []
    if provider != "openwakeword":
        blockers.append(f"Configured wake-word provider is '{provider}', not 'openwakeword'")
    if not openwakeword_installed:
        blockers.append("openWakeWord package is not installed")
    if not onnxruntime_installed:
        blockers.append("onnxruntime package is not installed for this Python runtime")
    if not model_present:
        blockers.append("No local 'hey nai' model file is present")
    blockers.append("No 'hey nai' activation test has been run on real local audio")
    blockers.append("No false-activation rate has been measured")

    return {
        "generated_at": _utc_now(),
        "purpose": (
            "Readiness diagnostic only; no dependencies installed, models downloaded, "
            "microphone opened, audio evaluated, or detection claimed."
        ),
        "detection_enabled": False,
        "activation_tested": False,
        "false_alarm_rate_measured": False,
        "acceptance_ready": not blockers,
        "checks": {
            "provider": {"status": "pass" if provider == "openwakeword" else "block", "value": provider},
            "python": {"status": "info", "value": python_version},
            "openwakeword_installed": {
                "status": "pass" if openwakeword_installed else "block",
                "value": openwakeword_installed,
            },
            "onnxruntime_installed": {
                "status": "pass" if onnxruntime_installed else "block",
                "value": onnxruntime_installed,
            },
            "hey_nai_model": {
                "status": "pass" if model_present else "block",
                "name": model_path.name,
                "present": model_present,
            },
            "pretrained_model_coverage": {
                "status": "block",
                "detail": (
                    "openWakeWord pretrained models are English-only and contain no "
                    "'hey nai' model; a custom model must be trained and evaluated."
                ),
            },
        },
        "blockers": blockers,
        "notes": [
            "Code licence is Apache-2.0; pretrained models are CC BY-NC-SA 4.0.",
            "No activation, confidence, latency, or false-alarm figure is reported.",
        ],
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output",
        type=Path,
        default=DEFAULT_OUTPUT,
        help=f"JSON report path (default: {DEFAULT_OUTPUT})",
    )
    args = parser.parse_args(argv)

    report = build_report()
    output = args.output if args.output.is_absolute() else ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"acceptance_ready={report['acceptance_ready']} blockers={len(report['blockers'])}")
    print(f"report={output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
