"""Secure, operator-driven management of allow-listed model files.

Controls implemented here:

* exact allow-listed HTTPS URLs and hosts only (no arbitrary repositories);
* pinned revisions and SHA-256 checks wherever the publisher supplied one;
* streaming downloads with byte limits, progress callbacks and a free-space
  pre-flight check;
* versioned on-disk layout with atomic file replacement;
* explicit removal restricted to the manager's own directory tree;
* file-hash verification kept strictly separate from capability verification;
* load/unload through an explicit no-shell argv runner in an isolated runtime;
* no repository code execution, no ``trust_remote_code``, no pip install from
  a model repository.

Capability claims are never inferred from a successful download.
"""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import time
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

from .catalog import (
    CATALOG,
    INSTALL_BLOCKED,
    INSTALL_DOWNLOADED,
    INSTALL_NOT_DOWNLOADED,
    INSTALL_REMOVED,
    VERIFY_BLOCKED,
    VERIFY_CAPABILITY,
    VERIFY_FILE_HASHES,
    VERIFY_FILE_INTEGRITY,
    VERIFY_UNVERIFIED,
    ArtifactFile,
    ModelArtifact,
    is_source_allowed,
)

Downloader = Callable[[str], Any]
Progress = Callable[[str, int, int | None], None]
DiskUsage = Callable[[str], os.statvfs_result | Any]
Runner = Callable[[str, ModelArtifact, Path], dict[str, object]]

_HASH_CHUNK = 1024 * 1024


class ModelManagerError(Exception):
    """A rejected or failed model-management operation."""


@dataclass(frozen=True, slots=True)
class DownloadPlan:
    filename: str
    url: str
    size_bytes: int | None
    sha256: str | None


def _default_downloader(url: str) -> Any:
    """Streaming HTTPS response-like object with a ``read`` method."""

    from urllib.request import urlopen

    return urlopen(url, timeout=60)


def _default_disk_usage(path: str) -> Any:
    return shutil.disk_usage(path)


class ModelManager:
    def __init__(
        self,
        root: Path,
        catalog: Mapping[str, ModelArtifact] | None = None,
        *,
        max_download_bytes: int = 4 * 1024 * 1024 * 1024,
        min_free_bytes: int = 512 * 1024 * 1024,
        downloader: Downloader | None = None,
        disk_usage: DiskUsage | None = None,
        runner: Runner | None = None,
    ) -> None:
        if max_download_bytes <= 0 or min_free_bytes <= 0:
            raise ValueError("Download and free-space limits must be positive")
        self.root = Path(root).resolve()
        self.catalog = dict(catalog or CATALOG)
        self.max_download_bytes = max_download_bytes
        self.min_free_bytes = min_free_bytes
        self._download = downloader or _default_downloader
        self._disk_usage = disk_usage or _default_disk_usage
        self._runner = runner
        self._state_path = self.root / "state.json"
        self._state = self._load_state()

    # ------------------------------------------------------------------
    # State helpers
    # ------------------------------------------------------------------
    def _load_state(self) -> dict[str, dict[str, object]]:
        if not self._state_path.is_file():
            return {}
        try:
            body = json.loads(self._state_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}
        if not isinstance(body, dict):
            return {}
        artifacts = body.get("artifacts", {})
        return artifacts if isinstance(artifacts, dict) else {}

    def _save_state(self) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        temp = self._state_path.with_suffix(".json.tmp")
        temp.write_text(
            json.dumps({"artifacts": self._state}, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        temp.replace(self._state_path)

    def _record(self, artifact_id: str) -> dict[str, object]:
        return self._state.setdefault(
            artifact_id,
            {
                "install_status": INSTALL_NOT_DOWNLOADED,
                "verification_status": VERIFY_UNVERIFIED,
                "files": {},
                "loaded": False,
                "updated_at": None,
            },
        )

    def _version_dir(self, artifact: ModelArtifact) -> Path:
        # A pinned revision is a safe path component; anything else is rejected
        # before this point by ``plan``.
        return (self.root / artifact.id / artifact.version).resolve()

    def _file_path(self, artifact: ModelArtifact, filename: str) -> Path:
        path = (self._version_dir(artifact) / filename).resolve()
        if not path.is_relative_to(self.root):
            raise ModelManagerError("Managed path escaped the model root")
        return path

    # ------------------------------------------------------------------
    # Planning and status
    # ------------------------------------------------------------------
    def _artifact(self, artifact_id: str) -> ModelArtifact:
        try:
            return self.catalog[artifact_id]
        except KeyError as exc:
            raise KeyError(f"Unknown model artefact: {artifact_id}") from exc

    def plan(self, artifact_id: str) -> list[DownloadPlan]:
        artifact = self._artifact(artifact_id)
        if artifact.install_status == INSTALL_BLOCKED:
            raise ModelManagerError(
                f"{artifact_id} is blocked by licence, gating, or runtime prerequisites"
            )
        if not artifact.downloadable:
            raise ModelManagerError(f"{artifact_id} has no allow-listed files")
        if "/" in artifact.version or "\\" in artifact.version or artifact.version == "not pinned":
            raise ModelManagerError(f"{artifact_id} is not pinned to an immutable revision")
        plans: list[DownloadPlan] = []
        for item in artifact.files:
            url = artifact.file_url(item.filename)
            if not is_source_allowed(url):
                raise ModelManagerError(f"Source {url} is not allow-listed")
            plans.append(DownloadPlan(item.filename, url, item.size_bytes, item.sha256))
        total = sum(plan.size_bytes or 0 for plan in plans)
        if total > self.max_download_bytes:
            raise ModelManagerError(
                f"Planned download of {total} bytes exceeds the {self.max_download_bytes}-byte limit"
            )
        return plans

    def status(self, artifact_id: str | None = None) -> list[dict[str, object]]:
        ids = [artifact_id] if artifact_id else sorted(self.catalog)
        result: list[dict[str, object]] = []
        for identifier in ids:
            artifact = self._artifact(identifier)
            record = self._record(identifier) if identifier in self._state else {}
            info = artifact.as_dict()
            info["install_status"] = record.get("install_status", artifact.install_status)
            info["verification_status"] = record.get(
                "verification_status", artifact.verification_status
            )
            info["loaded"] = bool(record.get("loaded", False))
            info["updated_at"] = record.get("updated_at")
            info["files_verified"] = len(record.get("files", {}))
            result.append(info)
        return result

    # ------------------------------------------------------------------
    # Download / verification / removal
    # ------------------------------------------------------------------
    @staticmethod
    def _file_digest(path: Path) -> str:
        digest = hashlib.sha256()
        with path.open("rb") as source:
            for chunk in iter(lambda: source.read(_HASH_CHUNK), b""):
                digest.update(chunk)
        return digest.hexdigest()

    def _already_valid(
        self, destination: Path, plan: DownloadPlan, previous: Mapping[str, object]
    ) -> bool:
        """Skip re-download only when a local file matches all known evidence."""

        if not destination.is_file():
            return False
        try:
            if plan.size_bytes is not None and destination.stat().st_size != plan.size_bytes:
                return False
            actual = self._file_digest(destination)
        except OSError:
            return False
        if plan.sha256 and actual != plan.sha256:
            return False
        observed = previous.get("observed_sha256")
        return not observed or observed == actual

    def _check_disk(self, required_bytes: int) -> None:
        try:
            usage = self._disk_usage(str(self.root if self.root.exists() else self.root.parent))
            free = int(usage.free)
        except OSError as exc:
            raise ModelManagerError(f"Could not check free disk space: {exc}") from exc
        if free < self.min_free_bytes + required_bytes:
            raise ModelManagerError(
                f"Insufficient free disk space: {free} bytes; need "
                f"{self.min_free_bytes + required_bytes}"
            )

    def _download_one(
        self,
        plan: DownloadPlan,
        destination: Path,
        progress: Progress | None,
    ) -> tuple[int, str]:
        url_parts = urlsplit(plan.url)
        if url_parts.scheme != "https" or not is_source_allowed(plan.url):
            raise ModelManagerError(f"Refusing non-allow-listed source: {plan.url}")
        destination.parent.mkdir(parents=True, exist_ok=True)
        temp = destination.with_suffix(destination.suffix + ".part")
        digest = hashlib.sha256()
        received = 0
        try:
            response = self._download(plan.url)
            stream = getattr(response, "raw", None) or response
            with stream as source, temp.open("wb") as target:
                while True:
                    chunk = source.read(_HASH_CHUNK)
                    if not chunk:
                        break
                    if not isinstance(chunk, bytes):
                        raise ModelManagerError("Download source returned non-bytes data")
                    received += len(chunk)
                    if received > self.max_download_bytes:
                        raise ModelManagerError("Download exceeded the configured byte limit")
                    if plan.size_bytes is not None and received > plan.size_bytes:
                        raise ModelManagerError(
                            f"{plan.filename} exceeded its catalogue size of {plan.size_bytes}"
                        )
                    digest.update(chunk)
                    target.write(chunk)
                    if progress is not None:
                        progress(plan.filename, received, plan.size_bytes)
        except ModelManagerError:
            temp.unlink(missing_ok=True)
            raise
        except Exception as exc:  # network and filesystem failures fail closed
            temp.unlink(missing_ok=True)
            raise ModelManagerError(f"Download failed for {plan.filename}: {exc}") from exc
        if plan.size_bytes is not None and received != plan.size_bytes:
            temp.unlink(missing_ok=True)
            raise ModelManagerError(
                f"{plan.filename} size mismatch: expected {plan.size_bytes}, got {received}"
            )
        if plan.sha256 and digest.hexdigest() != plan.sha256:
            temp.unlink(missing_ok=True)
            raise ModelManagerError(f"SHA-256 mismatch for {plan.filename}")
        temp.replace(destination)
        return received, digest.hexdigest()

    def install(
        self,
        artifact_id: str,
        *,
        progress: Progress | None = None,
    ) -> dict[str, object]:
        plans = self.plan(artifact_id)
        artifact = self.catalog[artifact_id]
        required = sum(plan.size_bytes or 0 for plan in plans)
        self._check_disk(required)
        version_dir = self._version_dir(artifact)
        record = self._record(artifact_id)
        previous = record.get("files", {})
        observed: dict[str, str] = {}
        for plan in plans:
            destination = self._file_path(artifact, plan.filename)
            prior = previous.get(plan.filename, {})
            if isinstance(prior, dict) and self._already_valid(destination, plan, prior):
                observed[plan.filename] = self._file_digest(destination)
                if progress is not None:
                    progress(plan.filename, plan.size_bytes or 0, plan.size_bytes)
                continue
            _, digest_hex = self._download_one(plan, destination, progress)
            observed[plan.filename] = digest_hex
        record.update(
            {
                "install_status": INSTALL_DOWNLOADED,
                "verification_status": (
                    VERIFY_FILE_HASHES
                    if artifact.all_files_hash_pinned
                    else VERIFY_FILE_INTEGRITY
                ),
                "files": {
                    item.filename: {
                        "sha256": item.sha256,
                        "size_bytes": item.size_bytes,
                        "observed_sha256": observed.get(item.filename),
                    }
                    for item in artifact.files
                },
                "loaded": False,
                "updated_at": time.time(),
                "version": artifact.version,
            }
        )
        self._save_state()
        result = self.status(artifact_id)[0]
        result["version_dir"] = str(version_dir)
        return result

    def verify(self, artifact_id: str) -> dict[str, object]:
        artifact = self._artifact(artifact_id)
        record = self._record(artifact_id)
        if record.get("install_status") != INSTALL_DOWNLOADED:
            raise ModelManagerError(f"{artifact_id} is not downloaded")
        for item in artifact.files:
            path = self._file_path(artifact, item.filename)
            if not path.is_file():
                raise ModelManagerError(f"Missing managed file: {item.filename}")
            digest = hashlib.sha256()
            with path.open("rb") as source:
                for chunk in iter(lambda: source.read(_HASH_CHUNK), b""):
                    digest.update(chunk)
            actual = digest.hexdigest()
            size = path.stat().st_size
            size_ok = item.size_bytes is None or size == item.size_bytes
            prior = record.get("files", {}).get(item.filename, {})
            observed = prior.get("observed_sha256") if isinstance(prior, dict) else None
            publisher_hash_ok = not item.sha256 or actual == item.sha256
            observed_ok = not observed or actual == observed
            if not size_ok or not publisher_hash_ok or not observed_ok:
                record["verification_status"] = VERIFY_BLOCKED
                record["updated_at"] = time.time()
                self._save_state()
                if not size_ok:
                    reason = f"Size mismatch for {item.filename}: expected {item.size_bytes}, got {size}"
                elif not publisher_hash_ok:
                    reason = f"SHA-256 mismatch for {item.filename}"
                else:
                    reason = f"SHA-256 changed since install for {item.filename}"
                raise ModelManagerError(reason)
        record["verification_status"] = (
            VERIFY_FILE_HASHES if artifact.all_files_hash_pinned else VERIFY_FILE_INTEGRITY
        )
        record["updated_at"] = time.time()
        self._save_state()
        return self.status(artifact_id)[0]

    def mark_capability_verified(self, artifact_id: str, report_path: str) -> dict[str, object]:
        """Only callable after a real evaluation report exists on disk."""

        path = Path(report_path).resolve()
        if not path.is_file():
            raise ModelManagerError("Capability report does not exist")
        try:
            report = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise ModelManagerError("Capability report is not valid JSON") from exc
        if not isinstance(report, dict):
            raise ModelManagerError("Capability report must be a JSON object")
        completed = report.get("status") == "COMPLETED_SMOKE"
        has_samples = isinstance(report.get("samples"), list) and bool(report["samples"])
        clean = not report.get("blockers")
        if not (completed and has_samples and clean):
            raise ModelManagerError(
                "Capability report must show COMPLETED_SMOKE with real samples and no blockers"
            )
        record = self._record(artifact_id)
        if record.get("verification_status") not in (VERIFY_FILE_HASHES, VERIFY_FILE_INTEGRITY):
            raise ModelManagerError("File integrity must be verified before capability verification")
        record.update(
            {
                "verification_status": VERIFY_CAPABILITY,
                "capability_report": str(path),
                "updated_at": time.time(),
            }
        )
        self._save_state()
        return self.status(artifact_id)[0]

    def remove(self, artifact_id: str) -> dict[str, object]:
        artifact = self._artifact(artifact_id)
        directory = self._version_dir(artifact)
        if directory != self.root and directory.is_relative_to(self.root):
            shutil.rmtree(directory, ignore_errors=True)
        record = self._record(artifact_id)
        record.update(
            {
                "install_status": INSTALL_REMOVED,
                "verification_status": VERIFY_UNVERIFIED,
                "files": {},
                "loaded": False,
                "updated_at": time.time(),
            }
        )
        self._save_state()
        return self.status(artifact_id)[0]

    # ------------------------------------------------------------------
    # Isolated runtime lifecycle
    # ------------------------------------------------------------------
    def set_runner(self, runner: Runner) -> None:
        """Attach an explicit no-shell runner (never inferred from a model repo)."""

        if not callable(runner):
            raise ModelManagerError("Runtime runner must be callable")
        self._runner = runner

    def load(self, artifact_id: str) -> dict[str, object]:
        return self._runtime_action("load", artifact_id)

    def unload(self, artifact_id: str) -> dict[str, object]:
        return self._runtime_action("unload", artifact_id)

    def _runtime_action(self, action: str, artifact_id: str) -> dict[str, object]:
        artifact = self.catalog[artifact_id]
        record = self._record(artifact_id)
        if record.get("install_status") != INSTALL_DOWNLOADED:
            raise ModelManagerError(f"{artifact_id} must be downloaded before load/unload")
        if record.get("verification_status") == VERIFY_BLOCKED:
            raise ModelManagerError(f"{artifact_id} failed hash verification")
        if self._runner is None:
            raise ModelManagerError(
                "No isolated runtime runner is configured; use scripts/manage_models.py "
                "with an explicit no-shell argv runner"
            )
        result = self._runner(action, artifact, self._version_dir(artifact))
        if not isinstance(result, dict):
            raise ModelManagerError("Runtime runner returned an invalid result")
        record["loaded"] = action == "load"
        record["updated_at"] = time.time()
        self._save_state()
        return {"action": action, "artifact": artifact_id, "result": result}
