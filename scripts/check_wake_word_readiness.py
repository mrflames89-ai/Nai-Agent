"""Non-generating Phase 6 wake-word readiness diagnostic.

This script inspects configuration and installed packages only. It never
installs dependencies, downloads models, opens a microphone, evaluates audio,
or reports an activation/false-alarm result. It exists so blockers are explicit
and no wake-word capability is claimed without evidence.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "reports" / "wake_word_readiness.json"
DEFAULT_MODEL_PATH = "data/models/openwakeword/hey_nai.onnx"

PROBE_CODE = """
import importlib, json, sys
from importlib.metadata import PackageNotFoundError, version

def probe(name):
    try:
        module = importlib.import_module(name)
        try:
            installed_version = version(name)
        except PackageNotFoundError:
            installed_version = getattr(module, "__version__", None)
        return {"installed": True, "version": installed_version, "error": None}
    except Exception as exc:
        return {
            "installed": False,
            "version": None,
            "error": f"{type(exc).__name__}: {exc}",
        }

print(json.dumps({
    "python": f"{sys.version_info[0]}.{sys.version_info[1]}.{sys.version_info[2]}",
    "executable": sys.executable,
    "openwakeword": probe("openwakeword"),
    "onnxruntime": probe("onnxruntime"),
    "numpy": probe("numpy"),
}))
"""


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _resolve(value: str) -> Path:
    path = Path(value).expanduser()
    return path if path.is_absolute() else (ROOT / path).resolve()


def _probe_runtime(interpreter: Path) -> dict[str, Any]:
    """Ask a selected interpreter to import the packages and report real versions."""

    try:
        completed = subprocess.run(
            [str(interpreter), "-c", PROBE_CODE],
            capture_output=True,
            text=True,
            # Cold openWakeWord/onnxruntime imports can be slow on first use;
            # a too-short timeout misreports installed packages as missing.
            timeout=120,
            check=True,
        )
        return json.loads(completed.stdout.strip())
    except (OSError, subprocess.SubprocessError, json.JSONDecodeError) as exc:
        failure = {"installed": False, "version": None, "error": f"{type(exc).__name__}: {exc}"}
        return {
            "python": None,
            "executable": str(interpreter),
            "openwakeword": dict(failure),
            "onnxruntime": dict(failure),
            "numpy": dict(failure),
            "error": failure["error"],
        }


def build_report(
    env: Mapping[str, str] | None = None, python: Path | None = None
) -> dict[str, Any]:
    """Build an honest readiness report without touching a model runtime."""

    environment: Mapping[str, str] = os.environ if env is None else env
    provider = environment.get("NAI_WAKE_WORD_PROVIDER", "none")
    model_value = environment.get("NAI_WAKE_WORD_MODEL_PATH", DEFAULT_MODEL_PATH)
    model_path = _resolve(model_value)

    interpreter = python or Path(sys.executable)
    probe = _probe_runtime(interpreter)
    ow_probe = probe.get("openwakeword", {})
    ort_probe = probe.get("onnxruntime", {})
    numpy_probe = probe.get("numpy", {})
    openwakeword_installed = bool(ow_probe.get("installed"))
    onnxruntime_installed = bool(ort_probe.get("installed"))

    model_present = model_path.is_file()

    blockers: list[str] = []
    if provider != "openwakeword":
        blockers.append(f"Configured wake-word provider is '{provider}', not 'openwakeword'")
    if not openwakeword_installed:
        blockers.append("openWakeWord package is not installed")
    if not onnxruntime_installed:
        blockers.append("onnxruntime package is not installed for the selected wake-word interpreter")
    if probe.get("error"):
        blockers.append(f"Could not probe the selected wake-word interpreter: {probe['error']}")
    for package, details in (
        ("openWakeWord", ow_probe),
        ("onnxruntime", ort_probe),
        ("numpy", numpy_probe),
    ):
        if details.get("error"):
            blockers.append(f"{package} import failed: {details['error']}")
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
            "python": {
                "status": "info",
                "value": probe.get("python"),
                "executable": probe.get("executable"),
                "error": probe.get("error"),
            },
            "openwakeword_installed": {
                "status": "pass" if openwakeword_installed else "block",
                "value": openwakeword_installed,
                "version": ow_probe.get("version"),
                "error": ow_probe.get("error"),
            },
            "onnxruntime_installed": {
                "status": "pass" if onnxruntime_installed else "block",
                "value": onnxruntime_installed,
                "version": ort_probe.get("version"),
                "error": ort_probe.get("error"),
            },
            "numpy": {
                "status": "pass" if numpy_probe.get("installed") else "block",
                "value": bool(numpy_probe.get("installed")),
                "version": numpy_probe.get("version"),
                "error": numpy_probe.get("error"),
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
            "The selected interpreter may be an isolated wake-word environment; it is not the backend interpreter unless explicitly chosen.",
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
    parser.add_argument(
        "--python",
        type=Path,
        default=None,
        help=(
            "Interpreter to probe for openWakeWord/onnxruntime "
            "(default: the interpreter running this script)"
        ),
    )
    args = parser.parse_args(argv)

    interpreter = _resolve(str(args.python)) if args.python else Path(sys.executable)
    report = build_report(python=interpreter)
    output = args.output if args.output.is_absolute() else ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"acceptance_ready={report['acceptance_ready']} blockers={len(report['blockers'])}")
    print(f"report={output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
