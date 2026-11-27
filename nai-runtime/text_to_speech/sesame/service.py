"""Loopback-only, fail-closed HTTP service for local Sesame CSM generation.

Run this only inside the isolated .venv-sesame on a CUDA host. The service
never binds a non-loopback interface and refuses every synthesize request
unless reports/sesame_evaluation.json contains real local audio evidence from
the pinned checkout. Request text and bearer tokens are never logged.
"""

from __future__ import annotations

import argparse
import hmac
import json
import os
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse

from .configuration import SesameConfig
from .gate import generation_gate

LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}
_MAX_BODY_BYTES = 8192
_MAX_TEXT_CHARS = 1000
_GENERATION_LOCK = threading.Lock()
_GENERATOR = None
_CONTEXT = None


def evidence_path() -> Path:
    override = os.getenv("NAI_SESAME_EVIDENCE_PATH")
    if override:
        return Path(override)
    return Path(__file__).resolve().parents[3] / "reports" / "sesame_evaluation.json"


def _cuda_status() -> tuple[bool, str]:
    try:
        from . import engine

        return True, engine.require_cuda()
    except Exception as exc:  # noqa: BLE001 - diagnostic must never crash the service
        return False, f"CUDA unavailable: {type(exc).__name__}: {str(exc)[:200]}"


def _generator_and_context():
    global _GENERATOR, _CONTEXT
    from . import engine

    if _GENERATOR is None:
        _GENERATOR = engine.load_generator("cuda")
        _CONTEXT = engine.build_context(_GENERATOR)
    return _GENERATOR, _CONTEXT


class SesameHandler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def _send_json(self, status: int, payload: dict) -> None:
        body = json.dumps(payload).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(body)

    def _send_wav(self, data: bytes) -> None:
        self.send_response(200)
        self.send_header("Content-Type", "audio/wav")
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Sesame-Gate", "verified")
        self.end_headers()
        self.wfile.write(data)

    def _authorized(self) -> bool:
        expected = os.getenv("NAI_SESAME_SERVICE_TOKEN")
        if not expected:
            return True
        return hmac.compare_digest(
            self.headers.get("Authorization", ""), f"Bearer {expected}"
        )

    def do_GET(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler API
        if urlparse(self.path).path != "/health":
            self._send_json(404, {"error": "not found"})
            return
        allowed, detail = generation_gate(evidence_path(), SesameConfig().pinned_commit)
        cuda_ok, cuda_detail = _cuda_status()
        self._send_json(
            200,
            {
                "provider": "sesame",
                "available": bool(allowed and cuda_ok),
                "generation_gate": allowed,
                "detail": detail if allowed else f"{detail}; {cuda_detail}",
                "device": cuda_detail if cuda_ok else None,
                "model": SesameConfig().model_checkpoint,
                "pinned_commit": SesameConfig().pinned_commit,
                "engine_loaded": _GENERATOR is not None,
                "capability_claimed": False,
            },
        )

    def do_POST(self) -> None:  # noqa: N802 - BaseHTTPRequestHandler API
        if urlparse(self.path).path != "/synthesize":
            self._send_json(404, {"error": "not found"})
            return
        if not self._authorized():
            self._send_json(401, {"error": "unauthorized"})
            return
        allowed, detail = generation_gate(evidence_path(), SesameConfig().pinned_commit)
        if not allowed:
            self._send_json(503, {"error": detail})
            return
        raw_length = self.headers.get("Content-Length", "0")
        try:
            length = int(raw_length)
        except ValueError:
            self._send_json(400, {"error": "invalid content length"})
            return
        if length <= 0 or length > _MAX_BODY_BYTES:
            self._send_json(400, {"error": "invalid request body size"})
            return
        try:
            payload = json.loads(self.rfile.read(length))
        except json.JSONDecodeError:
            self._send_json(400, {"error": "invalid JSON"})
            return
        if not isinstance(payload, dict):
            self._send_json(400, {"error": "request must be a JSON object"})
            return
        text = payload.get("text")
        if not isinstance(text, str) or not text.strip() or len(text) > _MAX_TEXT_CHARS:
            self._send_json(400, {"error": "text must be 1-1000 characters"})
            return
        max_ms = payload.get("max_audio_length_ms", 10_000)
        if not isinstance(max_ms, int) or not 1000 <= max_ms <= 10_000:
            self._send_json(400, {"error": "max_audio_length_ms must be 1000-10000"})
            return
        if payload.get("speaker", 0) != 0:
            self._send_json(400, {"error": "only speaker 0 is supported by this service"})
            return
        try:
            with _GENERATION_LOCK:
                generator, context = _generator_and_context()
                from .engine import synthesize_wav

                wav = synthesize_wav(
                    generator, context, text.strip(), max_audio_length_ms=max_ms
                )
        except Exception as exc:  # noqa: BLE001 - always fail closed on engine errors
            self._send_json(500, {"error": f"generation failed: {type(exc).__name__}"})
            return
        self._send_wav(wav)

    def log_message(self, format: str, *args: object) -> None:
        # Never write request bodies, text, or tokens to logs.
        return


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default=os.getenv("NAI_SESAME_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.getenv("NAI_SESAME_PORT", "9010")))
    args = parser.parse_args()
    if args.host not in LOOPBACK_HOSTS:
        raise SystemExit("Sesame service must bind to a loopback interface only")
    allowed, detail = generation_gate(evidence_path(), SesameConfig().pinned_commit)
    if not allowed:
        print(f"SESAME-03 gate closed: {detail}; generation requests will be refused")
    server = ThreadingHTTPServer((args.host, args.port), SesameHandler)
    print(f"Sesame service listening on http://{args.host}:{args.port} (loopback only)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
