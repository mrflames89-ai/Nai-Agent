"""Operator-driven, secure model management for Phase 11.

Examples (run from the repository root):

    .venv/Scripts/python scripts/manage_models.py status
    .venv/Scripts/python scripts/manage_models.py plan naijavox-2.0
    .venv/Scripts/python scripts/manage_models.py install naijavox-2.0 --yes
    .venv/Scripts/python scripts/manage_models.py verify naijavox-2.0
    .venv/Scripts/python scripts/manage_models.py load naijavox-2.0 \
        --runtime-python .venv-nlp/Scripts/python.exe
    .venv/Scripts/python scripts/manage_models.py unload naijavox-2.0
    .venv/Scripts/python scripts/manage_models.py remove naijavox-2.0 --yes

No operation downloads from an arbitrary URL, executes repository code, or
starts a long-lived server. Load/unload go through an audited no-shell argv
runner (``scripts/model_runtime.py``) in an explicitly supplied isolated
interpreter. A successful download is *never* reported as capability
verification; use ``scripts/evaluate_nigerian_asr.py`` and ``mark-verified``
for that, with a real evaluation report on disk.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "backend"))

from backend.app.config import resolve_project_path  # noqa: E402
from backend.app.services.models.manager import (  # noqa: E402
    ModelManager,
    ModelManagerError,
)

RUNNER = ROOT / "scripts" / "model_runtime.py"


def _manager(args: argparse.Namespace) -> ModelManager:
    root = resolve_project_path(args.root) if not Path(args.root).is_absolute() else Path(args.root)
    return ModelManager(
        root,
        max_download_bytes=args.max_download_bytes,
        min_free_bytes=args.min_free_bytes,
    )


def _print(value: object) -> None:
    print(json.dumps(value, indent=2, ensure_ascii=False, sort_keys=True))


def _confirm(args: argparse.Namespace, action: str, artifact_id: str) -> None:
    if not args.yes:
        raise SystemExit(
            f"Refusing to {action} '{artifact_id}' without explicit confirmation. "
            "Pass --yes after reviewing the artefact in the catalogue."
        )


def _build_runner(args: argparse.Namespace):
    interpreter = args.runtime_python
    if not interpreter:
        raise ModelManagerError(
            "load/unload require --runtime-python pointing at an isolated interpreter"
        )
    interpreter_path = Path(interpreter)
    if not interpreter_path.is_absolute():
        interpreter_path = (ROOT / interpreter_path).resolve()
    if not interpreter_path.is_file():
        raise ModelManagerError(f"Runtime interpreter does not exist: {interpreter_path}")
    if not RUNNER.is_file():
        raise ModelManagerError(f"Audited runtime runner is missing: {RUNNER}")

    def runner(action: str, artifact, directory: Path) -> dict[str, object]:
        # Fixed argv. shell=False is used, and no text from the model repository
        # is ever interpreted as a command, path glob, or import target.
        argv = [
            str(interpreter_path),
            str(RUNNER),
            action,
            artifact.id,
            str(directory),
        ]
        try:
            completed = subprocess.run(  # noqa: S603 - explicit argv, shell=False
                argv,
                cwd=str(ROOT),
                shell=False,
                capture_output=True,
                text=True,
                timeout=args.runtime_timeout,
                check=False,
            )
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise ModelManagerError(f"Isolated runtime failed: {exc}") from exc
        if completed.returncode != 0:
            raise ModelManagerError(
                f"Isolated runtime exited {completed.returncode}: "
                f"{completed.stderr.strip()[-1000:]}"
            )
        try:
            result = json.loads(completed.stdout)
        except ValueError as exc:
            raise ModelManagerError("Isolated runner returned invalid JSON") from exc
        if not isinstance(result, dict):
            raise ModelManagerError("Isolated runner returned a non-object result")
        return result

    return runner


def _progress(filename: str, received: int, total: int | None) -> None:
    if total:
        percent = min(100, received * 100 // total)
        print(
            f"\r  {filename}: {received}/{total} bytes ({percent}%)",
            end="",
            flush=True,
        )
        if received >= total:
            print()
    else:
        print(f"\r  {filename}: {received} bytes", end="", flush=True)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)

    def add_common(target: argparse.ArgumentParser, *, suppress: bool) -> None:
        default = argparse.SUPPRESS if suppress else None
        target.add_argument(
            "--root",
            default="data/models" if not suppress else default,
            help="Model store (relative to the repository root by default)",
        )
        target.add_argument(
            "--max-download-bytes",
            type=int,
            default=4 * 1024 * 1024 * 1024 if not suppress else default,
            help="Hard ceiling for a single managed download",
        )
        target.add_argument(
            "--min-free-bytes",
            type=int,
            default=512 * 1024 * 1024 if not suppress else default,
            help="Free disk space that must remain after download",
        )

    add_common(parser, suppress=False)
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("status", help="Show catalogue and on-disk status (no network)")

    plan = sub.add_parser("plan", help="Show the exact allow-listed download plan")
    plan.add_argument("artifact_id")

    install = sub.add_parser("install", help="Download an allow-listed artefact")
    install.add_argument("artifact_id")
    install.add_argument("--yes", action="store_true", help="Explicit operator confirmation")
    install.add_argument("--quiet", action="store_true", help="Suppress progress output")

    verify = sub.add_parser("verify", help="Re-check file hashes of a downloaded artefact")
    verify.add_argument("artifact_id")

    mark = sub.add_parser(
        "mark-verified",
        help="Mark capability verified only when a real evaluation report exists",
    )
    mark.add_argument("artifact_id")
    mark.add_argument("report", type=Path, help="Existing local evaluation report JSON")

    remove = sub.add_parser("remove", help="Delete a managed artefact from the model store")
    remove.add_argument("artifact_id")
    remove.add_argument("--yes", action="store_true", help="Explicit operator confirmation")

    for action in ("load", "unload"):
        item = sub.add_parser(
            action, help=f"Run the audited isolated {action} probe for an artefact"
        )
        item.add_argument("artifact_id")
        item.add_argument(
            "--runtime-python",
            help="Isolated interpreter (e.g. .venv-nlp/Scripts/python.exe)",
        )
        item.add_argument("--runtime-timeout", type=int, default=900)

    # Accept global options before or after the subcommand. SUPPRESS prevents a
    # subparser default from overwriting a value supplied to the main parser.
    for child in sub.choices.values():
        add_common(child, suppress=True)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        manager = _manager(args)
        if args.command == "status":
            _print(manager.status(getattr(args, "artifact_id", None)))
            return 0
        if args.command == "plan":
            _print(
                [
                    {
                        "filename": item.filename,
                        "url": item.url,
                        "size_bytes": item.size_bytes,
                        "sha256": item.sha256,
                    }
                    for item in manager.plan(args.artifact_id)
                ]
            )
            return 0
        if args.command == "install":
            _confirm(args, "install", args.artifact_id)
            _print(
                manager.install(
                    args.artifact_id,
                    progress=None if args.quiet else _progress,
                )
            )
            return 0
        if args.command == "verify":
            _print(manager.verify(args.artifact_id))
            return 0
        if args.command == "mark-verified":
            _print(manager.mark_capability_verified(args.artifact_id, str(args.report)))
            return 0
        if args.command == "remove":
            _confirm(args, "remove", args.artifact_id)
            _print(manager.remove(args.artifact_id))
            return 0
        manager.set_runner(_build_runner(args))
        _print(
            manager.load(args.artifact_id)
            if args.command == "load"
            else manager.unload(args.artifact_id)
        )
        return 0
    except (KeyError, ModelManagerError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
