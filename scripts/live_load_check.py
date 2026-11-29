"""Bounded live load/concurrency probe against the real local Ollama stack.

    .\\.venv\\Scripts\\python.exe scripts/live_load_check.py

The probe refuses to run unless the backend reports ``ollama`` and Ollama's own
loopback API confirms the requested model. It then sends a small, bounded number
of authenticated ``POST /api/v1/chat`` requests with a concurrency limit and
samples CPU/RAM with psutil. Results go to ``reports/live_load_check.json``.

No mock provider, simulated transport, or external inference API is used. The
report never stores passwords, session tokens, email addresses, or raw prompts.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import math
import os
import platform
import shutil
import subprocess
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from urllib.parse import urlparse

import httpx
import psutil

REPO_ROOT = Path(__file__).resolve().parents[1]
DEFAULT_OUTPUT = REPO_ROOT / "reports" / "live_load_check.json"
DEFAULT_PROMPT = "Reply with exactly: LOAD CHECK OK"
MAX_REQUESTS = 20
MAX_CONCURRENCY = 5


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def stats(values: list[float]) -> dict[str, float] | None:
    if not values:
        return None
    ordered = sorted(values)
    mean = sum(ordered) / len(ordered)
    p95_index = max(0, math.ceil(0.95 * len(ordered)) - 1)
    return {
        "min": round(ordered[0], 2),
        "mean": round(mean, 2),
        "p50": round(ordered[len(ordered) // 2], 2),
        "p95": round(ordered[p95_index], 2),
        "max": round(ordered[-1], 2),
    }


def backend_pids(api_base: str) -> list[int]:
    """Find the uvicorn PID via the listening socket, then via its command line."""

    port = urlparse(api_base).port or 8000
    found: set[int] = set()
    try:
        for conn in psutil.net_connections(kind="inet"):
            if conn.laddr and conn.laddr.port == port and conn.status == psutil.CONN_LISTEN:
                if conn.pid and conn.pid != os.getpid():
                    found.add(conn.pid)
    except (psutil.AccessDenied, OSError):
        pass
    if found:
        return sorted(found)
    try:
        for process in psutil.process_iter(["pid", "cmdline"]):
            cmdline = process.info.get("cmdline") or []
            if any("backend.app.main:app" in str(arg) for arg in cmdline):
                found.add(process.info["pid"])
    except (psutil.AccessDenied, OSError):
        pass
    return sorted(pid for pid in found if pid != os.getpid())


def ollama_pids() -> list[int]:
    found: set[int] = set()
    try:
        for process in psutil.process_iter(["pid", "name", "exe", "cmdline"]):
            if process.info["pid"] == os.getpid():
                continue
            name = str(process.info.get("name") or "").lower()
            exe = str(process.info.get("exe") or "").lower()
            cmdline = [str(arg).lower() for arg in (process.info.get("cmdline") or [])]
            if "ollama" in name or "ollama" in exe or any("ollama" in arg for arg in cmdline):
                found.add(process.info["pid"])
    except (psutil.AccessDenied, OSError):
        pass
    return sorted(found)


def gpu_snapshot() -> dict[str, Any]:
    if not shutil.which("nvidia-smi"):
        return {
            "available": False,
            "reason": "nvidia-smi not found; no NVIDIA/CUDA GPU reported on this host",
        }
    try:
        result = subprocess.run(
            [
                "nvidia-smi",
                "--query-gpu=name,memory.used,utilization.gpu",
                "--format=csv,noheader,nounits",
            ],
            capture_output=True,
            text=True,
            timeout=10,
            check=True,
        )
        return {"available": True, "raw": result.stdout.strip()}
    except (subprocess.SubprocessError, OSError) as exc:
        return {"available": False, "reason": f"nvidia-smi query failed: {type(exc).__name__}"}


class ResourceSampler(threading.Thread):
    """Sample backend/Ollama RSS and CPU plus system CPU while requests run."""

    def __init__(self, backend_pid: int | None, interval: float = 0.5) -> None:
        super().__init__(daemon=True)
        self.backend_pid = backend_pid
        self.interval = interval
        self._stop = threading.Event()
        self.samples: list[dict[str, Any]] = []
        self.backend_process = None
        self._ollama_processes: dict[int, psutil.Process] = {}
        if backend_pid is not None:
            try:
                self.backend_process = psutil.Process(backend_pid)
                self.backend_process.cpu_percent(interval=None)
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                self.backend_process = None
        psutil.cpu_percent(interval=None)

    def stop(self) -> None:
        self._stop.set()

    def _refresh_ollama_processes(self) -> None:
        current = set(ollama_pids())
        for pid in list(self._ollama_processes):
            if pid not in current:
                del self._ollama_processes[pid]
        for pid in current:
            if pid in self._ollama_processes:
                continue
            try:
                process = psutil.Process(pid)
                process.cpu_percent(interval=None)  # prime the cumulative counter
                self._ollama_processes[pid] = process
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue

    def run(self) -> None:
        started = time.perf_counter()
        while not self._stop.is_set():
            sample: dict[str, Any] = {
                "t_seconds": round(time.perf_counter() - started, 2),
                "system_cpu_percent": round(psutil.cpu_percent(interval=None), 2),
                "system_memory_percent": round(psutil.virtual_memory().percent, 2),
                "ollama_rss_mb": 0.0,
                "ollama_cpu_percent": 0.0,
                "backend_rss_mb": None,
                "backend_cpu_percent": None,
            }
            self._refresh_ollama_processes()
            ollama_rss = 0
            ollama_cpu = 0.0
            for process in self._ollama_processes.values():
                try:
                    ollama_rss += process.memory_info().rss
                    ollama_cpu += process.cpu_percent(interval=None)
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    continue
            sample["ollama_rss_mb"] = round(ollama_rss / (1024 * 1024), 2)
            sample["ollama_cpu_percent"] = round(ollama_cpu, 2)
            if self.backend_process is not None:
                try:
                    sample["backend_rss_mb"] = round(
                        self.backend_process.memory_info().rss / (1024 * 1024), 2
                    )
                    sample["backend_cpu_percent"] = round(
                        self.backend_process.cpu_percent(interval=None), 2
                    )
                except (psutil.NoSuchProcess, psutil.AccessDenied):
                    self.backend_process = None
            self.samples.append(sample)
            self._stop.wait(self.interval)


def resource_summary(sampler: ResourceSampler, backend_pid: int | None) -> dict[str, Any]:
    samples = sampler.samples
    if not samples:
        return {"samples": 0, "backend_pid": backend_pid, "ollama_pids": ollama_pids()}

    def peak(key: str) -> float | None:
        values = [float(item[key]) for item in samples if item.get(key) is not None]
        return round(max(values), 2) if values else None

    return {
        "sampler": "psutil",
        "sample_interval_seconds": sampler.interval,
        "samples": len(samples),
        "duration_seconds": samples[-1]["t_seconds"],
        "backend_pid": backend_pid,
        "ollama_pids": ollama_pids(),
        "peak_system_cpu_percent": peak("system_cpu_percent"),
        "peak_system_memory_percent": peak("system_memory_percent"),
        "peak_backend_rss_mb": peak("backend_rss_mb"),
        "peak_backend_cpu_percent": peak("backend_cpu_percent"),
        "peak_ollama_rss_mb": peak("ollama_rss_mb"),
        "peak_ollama_cpu_percent": peak("ollama_cpu_percent"),
        "raw_samples": samples,
    }


def check(name: str, passed: bool, detail: str) -> dict[str, Any]:
    return {"name": name, "passed": bool(passed), "detail": detail}


def write_report(report: dict[str, Any], output: Path) -> None:
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"Report written to {output}")


async def load_requests(
    api: str,
    token: str,
    model: str,
    prompt: str,
    count: int,
    concurrency: int,
    timeout_seconds: float,
) -> tuple[list[dict[str, Any]], float, int]:
    semaphore = asyncio.Semaphore(concurrency)
    counter_lock = asyncio.Lock()
    in_flight = 0
    max_in_flight = 0
    results: list[dict[str, Any]] = []

    limits = httpx.Limits(max_connections=concurrency, max_keepalive_connections=concurrency)
    async with httpx.AsyncClient(
        timeout=httpx.Timeout(timeout_seconds, connect=5), limits=limits
    ) as client:
        headers = {"Authorization": f"Bearer {token}"}

        async def one(index: int) -> dict[str, Any]:
            nonlocal in_flight, max_in_flight
            started = time.perf_counter()
            async with semaphore:
                async with counter_lock:
                    in_flight += 1
                    max_in_flight = max(max_in_flight, in_flight)
                try:
                    response = await client.post(
                        f"{api}/api/v1/chat",
                        headers=headers,
                        json={"message": prompt},
                    )
                    body = response.json() if response.status_code == 200 else {}
                    content = str(body.get("content") or "")
                    provider = str(body.get("provider") or "")
                    ok = (
                        response.status_code == 200
                        and provider == "ollama"
                        and bool(content.strip())
                        and "offline test provider" not in content.lower()
                    )
                    return {
                        "index": index,
                        "ok": ok,
                        "http_status": response.status_code,
                        "latency_ms": round((time.perf_counter() - started) * 1000, 1),
                        "provider": provider,
                        "model_reported": body.get("model"),
                        "content_chars": len(content),
                        "content_prefix": content[:80],
                        "conversation_created": bool(body.get("conversation_id")),
                        "error": None if ok else f"HTTP {response.status_code}: non-real response",
                    }
                except Exception as exc:  # noqa: BLE001 - every failure must be recorded
                    return {
                        "index": index,
                        "ok": False,
                        "http_status": None,
                        "latency_ms": round((time.perf_counter() - started) * 1000, 1),
                        "provider": None,
                        "model_reported": None,
                        "content_chars": 0,
                        "content_prefix": "",
                        "conversation_created": False,
                        "error": f"{type(exc).__name__}: {str(exc)[:200]}",
                    }
                finally:
                    async with counter_lock:
                        in_flight -= 1

        wall_started = time.perf_counter()
        results = await asyncio.gather(*(one(i + 1) for i in range(count)))
        wall_seconds = time.perf_counter() - wall_started
    return list(results), round(wall_seconds, 3), max_in_flight


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api-base", default="http://127.0.0.1:8000")
    parser.add_argument("--ollama-base", default="http://127.0.0.1:11434")
    parser.add_argument("--model", default="qwen3:4b")
    parser.add_argument("--requests", type=int, default=6)
    parser.add_argument("--concurrency", type=int, default=3)
    parser.add_argument("--timeout-seconds", type=float, default=180.0)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    if not 1 <= args.requests <= MAX_REQUESTS:
        parser.error(f"--requests must be 1..{MAX_REQUESTS} to keep the probe bounded")
    if not 1 <= args.concurrency <= MAX_CONCURRENCY:
        parser.error(f"--concurrency must be 1..{MAX_CONCURRENCY} to keep the probe bounded")
    if args.concurrency > args.requests:
        parser.error("--concurrency cannot exceed --requests")

    api = args.api_base.rstrip("/")
    ollama = args.ollama_base.rstrip("/")
    report: dict[str, Any] = {
        "generated_at": utc_now(),
        "purpose": "Bounded live load/concurrency evidence for real local Ollama inference",
        "provider": "ollama",
        "mock_used": False,
        "external_inference_used": False,
        "notes": [
            "A short generic prompt is used; no private or user-supplied text is sent.",
            "Pass/fail covers delivery, provider identity, and bounded concurrency only.",
            "This is not an SLA, quality evaluation, or production capacity certification.",
        ],
        "environment": {
            "python": platform.python_version(),
            "platform": platform.platform(),
            "cpu_count": psutil.cpu_count(),
            "gpu": gpu_snapshot(),
        },
        "configuration": {
            "api_base": api,
            "ollama_base": ollama,
            "model": args.model,
            "requested_requests": args.requests,
            "requested_concurrency": args.concurrency,
            "timeout_seconds": args.timeout_seconds,
            "prompt_chars": len(DEFAULT_PROMPT),
        },
        "preflight": {},
        "load": {},
        "resources": {},
        "acceptance": {},
        "blockers": [],
    }

    pids = backend_pids(api)
    blockers = report["blockers"]
    if not pids:
        blockers.append("backend_listener_pid_not_found; backend resource sampling unavailable")

    with httpx.Client(timeout=httpx.Timeout(15, connect=5)) as client:
        try:
            ai = client.get(f"{api}/api/v1/health/ai")
            ai_body = ai.json() if ai.status_code == 200 else {}
        except (httpx.HTTPError, ValueError) as exc:
            ai = None
            ai_body = {}
            blockers.append(f"backend_health_unavailable: {type(exc).__name__}")
        ai_ok = (
            ai is not None
            and ai.status_code == 200
            and ai_body.get("provider") == "ollama"
            and ai_body.get("available") is True
            and ai_body.get("model") == args.model
        )
        if not ai_ok:
            blockers.append(
                "backend_health_ai did not confirm real ollama provider and exact model tag"
            )

        try:
            tags = client.get(f"{ollama}/api/tags")
            names = [str(item.get("name", "")) for item in tags.json().get("models", [])]
        except (httpx.HTTPError, ValueError) as exc:
            tags = None
            names = []
            blockers.append(f"ollama_tags_unavailable: {type(exc).__name__}")
        model_present = args.model in names
        if not model_present:
            blockers.append(f"model {args.model} not present in Ollama /api/tags")

        report["preflight"] = {
            "backend_health_ai_status": ai.status_code if ai is not None else None,
            "backend_health_ai": ai_body,
            "backend_ollama_confirmed": ai_ok,
            "ollama_tags_status": tags.status_code if tags is not None else None,
            "ollama_models": names,
            "requested_model_present": model_present,
        }

        if not ai_ok or not model_present:
            report["acceptance"] = {
                "passed": False,
                "checks": [check("real_provider_preflight", False, "; ".join(blockers))],
            }
            write_report(report, args.output)
            print(json.dumps(report, indent=2))
            return 1

        email = f"load-{uuid.uuid4().hex[:10]}@example.test"
        password = "load-check-password"
        try:
            registration = client.post(
                f"{api}/api/v1/auth/register",
                json={"email": email, "password": password, "display_name": "Load Check"},
            )
            registration_body = registration.json() if registration.status_code == 201 else {}
        except (httpx.HTTPError, ValueError) as exc:
            blockers.append(f"registration_failed: {type(exc).__name__}")
            write_report(report, args.output)
            print(json.dumps(report, indent=2))
            return 1
        if registration.status_code != 201 or "access_token" not in registration_body:
            blockers.append(f"registration_failed: HTTP {registration.status_code}")
            report["acceptance"] = {
                "passed": False,
                "checks": [check("registration", False, blockers[-1])],
            }
            write_report(report, args.output)
            print(json.dumps(report, indent=2))
            return 1
        # Never persist the token, email, password, or session cookie.
        token = registration_body["access_token"]
        report["preflight"]["registration_status"] = registration.status_code

    sampler = ResourceSampler(pids[0] if pids else None)
    sampler.start()
    try:
        results, wall_seconds, observed_max = asyncio.run(
            load_requests(
                api,
                token,
                args.model,
                DEFAULT_PROMPT,
                args.requests,
                args.concurrency,
                args.timeout_seconds,
            )
        )
    finally:
        sampler.stop()
        sampler.join(timeout=5)

    latencies = [item["latency_ms"] for item in results]
    succeeded = [item for item in results if item["ok"]]
    failures = [item for item in results if not item["ok"]]
    report["load"] = {
        "completed": len(results),
        "succeeded": len(succeeded),
        "failed": len(failures),
        "wall_seconds": wall_seconds,
        "requests_per_second": round(len(succeeded) / wall_seconds, 3) if wall_seconds else None,
        "planned_concurrency": args.concurrency,
        "observed_max_in_flight": observed_max,
        "latency_ms": stats(latencies),
        "per_request": results,
        "failures": failures,
    }
    report["resources"] = resource_summary(sampler, pids[0] if pids else None)

    checks = [
        check(
            "real_provider_preflight",
            ai_ok and model_present,
            f"backend ollama={ai_ok}, model_present={model_present}",
        ),
        check(
            "all_requests_succeeded",
            len(results) == args.requests and not failures,
            f"{len(succeeded)}/{args.requests} succeeded, {len(failures)} failed",
        ),
        check(
            "provider_ollama_every_response",
            all(item["provider"] == "ollama" for item in results),
            f"{sum(1 for item in results if item['provider'] == 'ollama')}/{len(results)}",
        ),
        check(
            "nonempty_content_every_response",
            all(item["content_chars"] > 0 for item in results),
            f"{sum(1 for item in results if item['content_chars'] > 0)}/{len(results)}",
        ),
        check(
            "bounded_concurrency_respected",
            observed_max <= args.concurrency and observed_max >= 1,
            f"observed max in flight {observed_max}, limit {args.concurrency}",
        ),
        check(
            "resource_samples_collected",
            len(sampler.samples) >= 2,
            f"{len(sampler.samples)} psutil samples",
        ),
    ]
    if failures:
        blockers.append(
            f"{len(failures)} request(s) failed; first error: {failures[0]['error']}"
        )
    report["acceptance"] = {
        "passed": all(item["passed"] for item in checks),
        "checks": checks,
    }

    write_report(report, args.output)
    print(
        json.dumps(
            {
                "model": args.model,
                "requests": args.requests,
                "concurrency": args.concurrency,
                "succeeded": len(succeeded),
                "failed": len(failures),
                "wall_seconds": wall_seconds,
                "latency_ms": report["load"]["latency_ms"],
                "acceptance": report["acceptance"],
                "blockers": blockers,
            },
            indent=2,
        )
    )
    return 0 if report["acceptance"]["passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
