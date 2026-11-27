"""Fail-closed gate for Sesame audio generation.

Generation is allowed only when a locally produced SESAME-03 report confirms
real audio from the pinned checkout. No network service and no model import are
needed to evaluate this gate, so it can be tested on hosts without CUDA.
"""

from __future__ import annotations

import json
from pathlib import Path

DEFAULT_EVIDENCE_PATH = Path("reports/sesame_evaluation.json")


def generation_gate(
    evidence_path: Path = DEFAULT_EVIDENCE_PATH,
    expected_commit: str = "daed31e6d42cf71873999075de204fa37d2acec3",
) -> tuple[bool, str]:
    """Return (allowed, detail) from local evidence only."""

    path = Path(evidence_path)
    if not path.is_file():
        return (
            False,
            "No SESAME-03 evidence. Run scripts/evaluate_sesame.py on a CUDA host.",
        )
    try:
        report = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        return False, f"SESAME-03 evidence is unreadable: {exc}"
    if not isinstance(report, dict):
        return False, "SESAME-03 evidence must be a JSON object"
    if report.get("pinned_commit") != expected_commit:
        return False, "SESAME-03 evidence commit does not match the pinned checkout"
    if report.get("generation_verified") is not True:
        return False, "SESAME-03 evidence does not confirm real audio generation"
    if not isinstance(report.get("audio_sha256"), str) or not report["audio_sha256"]:
        return False, "SESAME-03 evidence has no audio hash"
    return True, "Real local audio evidence verified; generation allowed on this host"
