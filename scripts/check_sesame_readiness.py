"""Non-generating diagnostic for Sesame CSM readiness (SESAME-02).

This script inspects the host and local checkout but never installs Sesame
dependencies, downloads weights, runs the official example, or generates audio.
It exists to make blockers explicit instead of claiming an unverified TTS
capability.
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Callable, Mapping

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = ROOT / "reports" / "sesame_readiness.json"
PINNED_COMMIT = "daed31e6d42cf71873999075de204fa37d2acec3"
RECOMMENDED_PYTHON = (3, 10)

RunFunction = Callable[..., Any]
WhichFunction = Callable[[str], str | None]


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _git_head(root: Path, run: RunFunction) -> str | None:
    checkout = root / "third_party" / "csm"
    if not checkout.is_dir():
        return None
    result = run(
        ["git", "-C", str(checkout), "rev-parse", "HEAD"],
        capture_output=True,
        text=True,
        check=False,
    )
    head = (result.stdout or "").strip()
    return head or None


def _nvidia_smi(which: WhichFunction, run: RunFunction) -> dict[str, Any]:
    executable = which("nvidia-smi")
    if not executable:
        return {"detected": False, "detail": "nvidia-smi not found on PATH"}
    try:
        result = run([executable, "-L"], capture_output=True, text=True, check=False)
    except OSError as exc:  # pragma: no cover - depends on host PATH
        return {"detected": False, "detail": f"nvidia-smi could not run: {type(exc).__name__}"}
    output = result.stdout or ""
    detected = result.returncode == 0 and "GPU " in output
    return {
        "detected": detected,
        "detail": output.strip().splitlines()[0] if output.strip() else "nvidia-smi returned no data",
    }


def build_report(
    root: Path = ROOT,
    env: Mapping[str, str] | None = None,
    version_info: tuple[int, int, int] | None = None,
    which: WhichFunction = shutil.which,
    run: RunFunction = subprocess.run,
) -> dict[str, Any]:
    """Build an honest readiness report without touching a model runtime."""

    environment: Mapping[str, str] = os.environ if env is None else env
    version = tuple(version_info) if version_info else tuple(sys.version_info[:3])
    head = _git_head(root, run)
    gpu = _nvidia_smi(which, run)
    ffmpeg = which("ffmpeg")

    hf_home = Path(environment.get("HF_HOME", Path.home() / ".cache" / "huggingface"))
    hub_cache = hf_home / "hub"
    csm_cached = (hub_cache / "models--sesame--csm-1b").is_dir()
    llama_cached = (hub_cache / "models--meta-llama--Llama-3.2-1B").is_dir()
    token_configured = bool(
        environment.get("HF_TOKEN") or environment.get("HUGGING_FACE_HUB_TOKEN")
    )

    venv_value = environment.get("NAI_SESAME_VENV")
    isolated_venv = Path(venv_value) if venv_value else (root / ".venv-sesame")
    python_matches = version[:2] == RECOMMENDED_PYTHON

    blockers: list[str] = []
    if head != PINNED_COMMIT:
        blockers.append("Sesame checkout is missing or not at the pinned commit")
    if not gpu["detected"]:
        blockers.append("No NVIDIA/CUDA GPU detected")
    if not python_matches:
        blockers.append(
            f"Host Python {version[0]}.{version[1]}.{version[2]} does not match recommended 3.10"
        )
    if token_configured is False:
        blockers.append("Hugging Face token not configured; gated weight access unverified")
    if csm_cached is False:
        blockers.append("sesame/csm-1b weights are not cached or downloaded")
    if not isolated_venv.is_dir():
        blockers.append("No isolated Sesame virtual environment found")
    if not ffmpeg:
        blockers.append("ffmpeg not installed on PATH")

    return {
        "generated_at": _utc_now(),
        "purpose": "Readiness diagnostic only; no dependencies installed, weights downloaded, example run, or audio generated.",
        "generation_enabled": False,
        "acceptance_ready": not blockers,
        "checks": {
            "pinned_checkout": {
                "status": "pass" if head == PINNED_COMMIT else "block",
                "value": head,
                "expected": PINNED_COMMIT,
            },
            "cuda_gpu": {
                "status": "pass" if gpu["detected"] else "block",
                "value": gpu["detected"],
                "detail": gpu["detail"],
            },
            "python": {
                "status": "pass" if python_matches else "block",
                "value": f"{version[0]}.{version[1]}.{version[2]}",
                "expected": "3.10",
            },
            "hugging_face_token": {
                "status": "pass" if token_configured else "block",
                "value": token_configured,
                "detail": "Boolean only; token value is never read into this report.",
            },
            "model_cache": {
                "status": "pass" if csm_cached else "block",
                "csm_1b_cached": csm_cached,
                "gated_llama_cached": llama_cached,
                "detail": "The Transformers path may avoid the separate gated Llama download; unverified here.",
            },
            "isolated_environment": {
                "status": "pass" if isolated_venv.is_dir() else "block",
                "path": str(isolated_venv),
            },
            "ffmpeg": {
                "status": "pass" if ffmpeg else "block",
                "value": ffmpeg,
            },
        },
        "blockers": blockers,
        "notes": [
            "This diagnostic cannot prove that the official example runs; SESAME-03 remains unverified.",
            "No audio has been generated, and the NAI adapter remains non-generating.",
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
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"acceptance_ready={report['acceptance_ready']} blockers={len(report['blockers'])}")
    print(f"report={args.output}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
