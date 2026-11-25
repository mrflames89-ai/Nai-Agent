"""Tests for the non-generating Sesame readiness diagnostic."""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts" / "check_sesame_readiness.py"
spec = importlib.util.spec_from_file_location("check_sesame_readiness", SCRIPT)
assert spec is not None and spec.loader is not None
readiness = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = readiness
spec.loader.exec_module(readiness)


def _fake_run(cmd: list[str], **_: object) -> SimpleNamespace:
    if "rev-parse" in cmd:
        return SimpleNamespace(stdout=readiness.PINNED_COMMIT + "\n", stderr="", returncode=0)
    return SimpleNamespace(stdout="", stderr="", returncode=1)


def test_report_records_blockers_without_generating_audio(tmp_path: Path) -> None:
    (tmp_path / "third_party" / "csm").mkdir(parents=True)
    report = readiness.build_report(
        root=tmp_path,
        env={"HF_HOME": str(tmp_path / "hf")},
        version_info=(3, 15, 1),
        which=lambda _: None,
        run=_fake_run,
    )

    assert report["generation_enabled"] is False
    assert report["acceptance_ready"] is False
    assert report["checks"]["pinned_checkout"]["status"] == "pass"
    assert report["checks"]["cuda_gpu"]["status"] == "block"
    assert report["checks"]["python"]["status"] == "block"
    assert "No NVIDIA/CUDA GPU detected" in report["blockers"]
    assert "Host Python 3.15.1 does not match recommended 3.10" in report["blockers"]


def test_token_values_are_never_included(tmp_path: Path) -> None:
    (tmp_path / "third_party" / "csm").mkdir(parents=True)
    secret = "super-secret-token-value"
    report = readiness.build_report(
        root=tmp_path,
        env={"HF_TOKEN": secret, "HF_HOME": str(tmp_path / "hf")},
        version_info=(3, 10, 0),
        which=lambda name: "/usr/bin/" + name if name == "nvidia-smi" else None,
        run=_fake_run,
    )

    assert secret not in repr(report)
    assert report["checks"]["hugging_face_token"]["value"] is True
