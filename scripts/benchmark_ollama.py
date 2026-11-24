"""Benchmark local Ollama inference and write a JSON report.

Run with the backend venv so httpx/psutil are available:

    .\\.venv\\Scripts\\python.exe scripts/benchmark_ollama.py

The script talks directly to Ollama's loopback API. It never exposes Ollama to
the LAN and does not modify the model or the NAI application database.
"""

from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import threading
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
import psutil

SYSTEM_PROMPT = (
    "You are NAI, a helpful, concise local assistant. Answer in clear English. "
    "You have no access to external systems unless a tool is explicitly provided."
)


class ResourceSampler(threading.Thread):
    """Sample Ollama process memory/CPU and system CPU while inference runs."""

    def __init__(self, interval: float = 0.1) -> None:
        super().__init__(daemon=True)
        self.interval = interval
        self._stop = threading.Event()
        self.peak_ollama_rss_mb = 0.0
        self.peak_ollama_cpu_percent = 0.0
        self.peak_system_cpu_percent = 0.0
        self.samples = 0

    def stop(self) -> None:
        self._stop.set()

    def run(self) -> None:
        while not self._stop.is_set():
            try:
                ollama_rss = 0
                ollama_cpu = 0.0
                for process in psutil.process_iter(["name", "memory_info"]):
                    name = (process.info.get("name") or "").lower()
                    if "ollama" not in name:
                        continue
                    try:
                        ollama_rss += process.info["memory_info"].rss
                        ollama_cpu += process.cpu_percent(interval=None)
                    except (psutil.NoSuchProcess, psutil.AccessDenied):
                        continue
                self.peak_ollama_rss_mb = max(
                    self.peak_ollama_rss_mb, round(ollama_rss / (1024 * 1024), 2)
                )
                self.peak_ollama_cpu_percent = max(
                    self.peak_ollama_cpu_percent, round(ollama_cpu, 2)
                )
                self.peak_system_cpu_percent = max(
                    self.peak_system_cpu_percent, round(psutil.cpu_percent(interval=None), 2)
                )
                self.samples += 1
            except Exception:
                # Sampling must never break the benchmark.
                pass
            self._stop.wait(self.interval)


def nvidia_snapshot() -> dict[str, Any]:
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


def ollama_version(executable: str = "ollama") -> str:
    try:
        result = subprocess.run(
            [executable, "--version"], capture_output=True, text=True, timeout=10, check=True
        )
        return result.stdout.strip()
    except (subprocess.SubprocessError, OSError):
        return "CLI version unavailable"


def model_details(client: httpx.Client, model: str) -> dict[str, Any]:
    # Ollama's /api/show endpoint takes the model name in a JSON body.
    response = client.post("/api/show", json={"name": model})
    response.raise_for_status()
    body = response.json()
    details = body.get("details", {}) if isinstance(body, dict) else {}
    return {
        "requested_tag": model,
        "family": details.get("family"),
        "parameter_size": details.get("parameter_size"),
        "quantization_level": details.get("quantization_level"),
        "format": details.get("format"),
        "details": details,
    }


def available_models(client: httpx.Client) -> list[str]:
    response = client.get("/api/tags")
    response.raise_for_status()
    body = response.json()
    return [str(item.get("name", "")) for item in body.get("models", [])]


def run_scenario(
    client: httpx.Client,
    model: str,
    name: str,
    messages: list[dict[str, str]],
    num_predict: int = 256,
) -> dict[str, Any]:
    sampler = ResourceSampler()
    sampler.start()
    first_token_at: float | None = None
    chunks: list[str] = []
    thinking_chunks: list[str] = []
    final: dict[str, Any] = {}
    started = time.perf_counter()
    try:
        with client.stream(
            "POST",
            "/api/chat",
            json={
                "model": model,
                "messages": messages,
                "stream": True,
                "options": {"num_predict": num_predict},
            },
        ) as response:
            if not response.is_success:
                response.read()
                raise RuntimeError(
                    f"Ollama returned HTTP {response.status_code}: {response.text[:200]}"
                )
            for line in response.iter_lines():
                if not line.strip():
                    continue
                body = json.loads(line)
                if isinstance(body, dict) and body.get("error"):
                    raise RuntimeError(str(body["error"])[:300])
                message = body.get("message", {}) if isinstance(body, dict) else {}
                message = message if isinstance(message, dict) else {}
                thinking = str(message.get("thinking", ""))
                if thinking:
                    thinking_chunks.append(thinking)
                delta = str(message.get("content", ""))
                if delta:
                    if first_token_at is None:
                        first_token_at = time.perf_counter()
                    chunks.append(delta)
                if isinstance(body, dict) and body.get("done"):
                    final = body
    finally:
        sampler.stop()
        sampler.join(timeout=2)

    total_seconds = time.perf_counter() - started
    output = "".join(chunks)
    eval_count = int(final.get("eval_count", 0) or 0)
    eval_duration_ns = int(final.get("eval_duration", 0) or 0)
    if eval_count and eval_duration_ns:
        tokens_per_second = round(eval_count / (eval_duration_ns / 1_000_000_000), 2)
        token_method = "Ollama eval_count / eval_duration"
    else:
        tokens_per_second = round(len(output.split()) / total_seconds, 2) if total_seconds else 0.0
        token_method = "whitespace token estimate (Ollama stats unavailable)"

    return {
        "scenario": name,
        "prompt": messages[-1]["content"],
        "response": output,
        "response_chars": len(output),
        "response_words": len(output.split()),
        "thinking_chars": len("".join(thinking_chunks)),
        "ttft_seconds": round(first_token_at - started, 3) if first_token_at else None,
        "total_seconds": round(total_seconds, 3),
        "eval_count": eval_count,
        "eval_duration_ns": eval_duration_ns,
        "tokens_per_second": tokens_per_second,
        "tokens_per_second_method": token_method,
        "peak_ollama_rss_mb": sampler.peak_ollama_rss_mb,
        "peak_ollama_cpu_percent": sampler.peak_ollama_cpu_percent,
        "peak_system_cpu_percent": sampler.peak_system_cpu_percent,
        "resource_samples": sampler.samples,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default="http://127.0.0.1:11434")
    parser.add_argument("--model", default="qwen3:4b")
    parser.add_argument("--ollama-exe", default="ollama")
    parser.add_argument("--output", default="reports/ollama_benchmark.json")
    args = parser.parse_args()

    base_url = args.base_url.rstrip("/")
    if not base_url.startswith(("http://127.0.0.1", "http://localhost")):
        raise SystemExit("Refusing to benchmark a non-loopback Ollama endpoint")

    client = httpx.Client(base_url=base_url, timeout=httpx.Timeout(600, connect=5))
    try:
        tags = available_models(client)
        if args.model not in tags and not any(tag.split(":")[0] == args.model.split(":")[0] for tag in tags):
            raise SystemExit(f"Model {args.model!r} is not available. Local models: {tags}")
        report: dict[str, Any] = {
            "generated_at": datetime.now(timezone.utc).isoformat(),
            "ollama_cli_version": ollama_version(args.ollama_exe),
            "ollama_cli_path": args.ollama_exe,
            "base_url": base_url,
            "model": model_details(client, args.model),
            "locally_available_models": tags,
            "gpu": nvidia_snapshot(),
            "scenarios": [],
        }

        basic = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": "In two sentences, explain why local AI can protect privacy."},
        ]
        multi_turn = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": "My favourite colour is blue."},
            {"role": "assistant", "content": "Noted: your favourite colour is blue."},
            {"role": "user", "content": "What did I just tell you is my favourite colour?"},
        ]
        long = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {
                "role": "user",
                "content": "Write a detailed 250-word explanation of modular software architecture. "
                "Use complete paragraphs.",
            },
        ]
        # Qwen3 thinks by default; leave headroom for reasoning + visible answer.
        report["scenarios"].append(run_scenario(client, args.model, "basic_qa", basic, 512))
        report["scenarios"].append(run_scenario(client, args.model, "multi_turn_context", multi_turn, 512))
        report["scenarios"].append(run_scenario(client, args.model, "long_response", long, 1024))
    finally:
        client.close()

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    print(f"\nReport written to {output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
