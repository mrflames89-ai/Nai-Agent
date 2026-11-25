"""Phase 11 tests: secure model catalogue and manager."""

from __future__ import annotations

import hashlib
from dataclasses import replace
from pathlib import Path

import pytest

from backend.app.services.models.catalog import (
    CATALOG,
    INSTALL_BLOCKED,
    INSTALL_DOWNLOADED,
    INSTALL_REMOVED,
    VERIFY_BLOCKED,
    VERIFY_CAPABILITY,
    VERIFY_FILE_HASHES,
    ArtifactFile,
    is_source_allowed,
)
from backend.app.services.models.manager import ModelManager, ModelManagerError


class FakeResponse:
    def __init__(self, payload: bytes) -> None:
        import io

        self.raw = io.BytesIO(payload)


@pytest.fixture
def tiny_catalog():
    payload = b"fake-model-bytes-for-manager-tests"
    digest = hashlib.sha256(payload).hexdigest()
    base = CATALOG["naijavox-2.0"]
    tiny = replace(
        base,
        files=(ArtifactFile("config.json", len(payload), digest),),
        size_bytes=len(payload),
    )
    return {tiny.id: tiny}, {tiny.file_url("config.json"): payload}, payload


def test_catalogue_pins_sources_and_licences() -> None:
    model = CATALOG["naijavox-2.0"]
    assert model.version == "22b94de94e59419cc9d6e25e6eaeceb1f1c42d00"
    assert model.license == "apache-2.0"
    assert model.files[-1].sha256
    assert model.as_dict()["verification_status"] == "UNVERIFIED"
    assert not CATALOG["wazobia-voice"].downloadable
    assert CATALOG["sesame-csm-1b"].gpu_required is True
    assert is_source_allowed(model.file_url("config.json"))
    assert not is_source_allowed("https://example.test/model.safetensors")
    assert not is_source_allowed("http://huggingface.co/Axiveri/NaijaVox-2.0/resolve/x/config.json")


def test_plan_enforces_allow_list_and_limits(tiny_catalog, tmp_path: Path) -> None:
    catalog, _, _ = tiny_catalog
    manager = ModelManager(tmp_path, catalog, max_download_bytes=8)
    with pytest.raises(ModelManagerError, match="exceeds"):
        manager.plan("naijavox-2.0")

    blocked = CATALOG["wazobia-voice"]
    manager = ModelManager(tmp_path, {blocked.id: blocked})
    with pytest.raises(ModelManagerError, match="blocked"):
        manager.plan(blocked.id)


def test_install_verify_tamper_remove(tiny_catalog, tmp_path: Path) -> None:
    catalog, urls, payload = tiny_catalog
    progress: list[tuple[str, int, int | None]] = []

    def downloader(url: str) -> FakeResponse:
        return FakeResponse(urls[url])

    manager = ModelManager(
        tmp_path,
        catalog,
        downloader=downloader,
        min_free_bytes=1,
        disk_usage=lambda _: type("Usage", (), {"free": 10 * 1024 * 1024})(),
    )
    installed = manager.install("naijavox-2.0", progress=lambda *args: progress.append(args))
    assert installed["install_status"] == INSTALL_DOWNLOADED
    assert installed["verification_status"] == VERIFY_FILE_HASHES
    assert installed["files_verified"] == 1
    assert progress[-1][1] == len(payload)

    target = tmp_path / "naijavox-2.0" / CATALOG["naijavox-2.0"].version / "config.json"
    assert target.read_bytes() == payload

    assert manager.verify("naijavox-2.0")["verification_status"] == VERIFY_FILE_HASHES
    target.write_bytes(b"tampered")
    with pytest.raises(ModelManagerError, match="mismatch"):
        manager.verify("naijavox-2.0")
    assert manager.status("naijavox-2.0")[0]["verification_status"] == VERIFY_BLOCKED

    removed = manager.remove("naijavox-2.0")
    assert removed["install_status"] == INSTALL_REMOVED
    assert not target.exists()


def test_unpinned_file_is_size_checked_and_reported_honestly(tmp_path: Path) -> None:
    """Size-checked files must never be described as hash-verified."""

    payload = b"0123456789"
    base = CATALOG["naijavox-2.0"]
    unpinned = replace(
        base,
        files=(ArtifactFile("config.json", len(payload), None),),
        size_bytes=len(payload),
    )
    manager = ModelManager(
        tmp_path,
        {unpinned.id: unpinned},
        downloader=lambda url: FakeResponse(payload),
    )
    installed = manager.install(unpinned.id)
    assert installed["verification_status"] == "FILE_INTEGRITY_VERIFIED"
    assert installed["hashed_file_count"] == 0

    target = tmp_path / unpinned.id / unpinned.version / "config.json"
    target.write_bytes(b"too short")
    with pytest.raises(ModelManagerError, match="Size mismatch"):
        manager.verify(unpinned.id)
    assert manager.status(unpinned.id)[0]["verification_status"] == "BLOCKED"

    # A same-size edit still fails against the hash observed at install time.
    target.write_bytes(b"abcdefghij")
    with pytest.raises(ModelManagerError, match="changed since install"):
        manager.verify(unpinned.id)

    # Re-installing the tampered file restores it from the allow-listed source
    # without re-downloading the intact one, and records a fresh observation.
    installed = manager.install(unpinned.id)
    assert installed["verification_status"] == "FILE_INTEGRITY_VERIFIED"
    assert manager.verify(unpinned.id)["verification_status"] == "FILE_INTEGRITY_VERIFIED"
    assert target.read_bytes() == payload


def test_capability_requires_real_report(tiny_catalog, tmp_path: Path) -> None:
    catalog, urls, _ = tiny_catalog
    manager = ModelManager(tmp_path, catalog, downloader=lambda url: FakeResponse(urls[url]))
    manager.install("naijavox-2.0")
    report = tmp_path / "report.json"
    with pytest.raises(ModelManagerError, match="does not exist"):
        manager.mark_capability_verified("naijavox-2.0", str(report))
    report.write_text(
        '{"status": "BLOCKED", "samples": [], "blockers": ["no torch"]}', encoding="utf-8"
    )
    with pytest.raises(ModelManagerError, match="COMPLETED_SMOKE"):
        manager.mark_capability_verified("naijavox-2.0", str(report))
    report.write_text(
        '{"status": "COMPLETED_SMOKE", "samples": [{"file": "a.wav"}], "blockers": []}',
        encoding="utf-8",
    )
    result = manager.mark_capability_verified("naijavox-2.0", str(report))
    assert result["verification_status"] == VERIFY_CAPABILITY


def test_size_limit_and_disk_check(tiny_catalog, tmp_path: Path) -> None:
    catalog, urls, _ = tiny_catalog
    manager = ModelManager(
        tmp_path,
        catalog,
        downloader=lambda url: FakeResponse(urls[url]),
        disk_usage=lambda _: type("Usage", (), {"free": 1})(),
    )
    with pytest.raises(ModelManagerError, match="disk space"):
        manager.install("naijavox-2.0")

    manager = ModelManager(
        tmp_path,
        catalog,
        downloader=lambda url: FakeResponse(b"too many bytes"),
    )
    with pytest.raises(ModelManagerError, match="size mismatch|SHA-256"):
        manager.install("naijavox-2.0")


def test_runtime_requires_explicit_no_shell_runner(tiny_catalog, tmp_path: Path) -> None:
    catalog, urls, _ = tiny_catalog
    calls: list[tuple[str, str]] = []
    manager = ModelManager(tmp_path, catalog, downloader=lambda url: FakeResponse(urls[url]))
    manager.install("naijavox-2.0")
    with pytest.raises(ModelManagerError, match="No isolated runtime runner"):
        manager.load("naijavox-2.0")

    manager.set_runner(lambda action, artifact, directory: calls.append((action, artifact.id)) or {"ok": True})
    result = manager.load("naijavox-2.0")
    assert result["action"] == "load"
    assert calls == [("load", "naijavox-2.0")]
    assert manager.unload("naijavox-2.0")["action"] == "unload"
    assert manager.status("naijavox-2.0")[0]["loaded"] is False
