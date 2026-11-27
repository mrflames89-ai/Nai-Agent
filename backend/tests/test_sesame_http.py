"""Sesame HTTP adapter tests with a mocked transport (no CUDA or weights needed)."""

from __future__ import annotations

import asyncio
import io
import struct
import uuid
import wave

import httpx
import pytest

from backend.app.config import Settings
from backend.app.services.tts.base import TTSServiceError
from backend.app.services.tts.factory import create_tts_service
from backend.app.services.tts.sesame_http import SesameHTTPService


def _settings(url: str = "http://127.0.0.1:9010") -> Settings:
    return Settings(sesame_service_url=url)


def _wav() -> bytes:
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(1)
        wav.setsampwidth(2)
        wav.setframerate(24_000)
        wav.writeframes(struct.pack("<h", 500) * 2400)
    return buffer.getvalue()


def _service(handler) -> SesameHTTPService:
    service = SesameHTTPService(_settings())
    service._client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return service


def test_non_loopback_url_is_rejected() -> None:
    with pytest.raises(TTSServiceError, match="loopback"):
        SesameHTTPService(_settings("http://example.com:9010"))


def test_factory_uses_sesame_only_when_configured() -> None:
    assert create_tts_service(Settings()).provider_name == "none"
    configured = Settings(tts_provider="sesame", sesame_service_url="http://127.0.0.1:9010")
    assert create_tts_service(configured).provider_name == "sesame"
    invalid = Settings(tts_provider="sesame", sesame_service_url="http://example.com")
    assert create_tts_service(invalid).provider_name == "none"


def test_health_passes_through_service_gate_state() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/health"
        return httpx.Response(
            200,
            json={
                "available": True,
                "detail": "Real local audio evidence verified",
                "model": "sesame/csm-1b",
            },
        )

    health = asyncio.run(_service(handler).check_health())
    assert health.available is True
    assert health.provider == "sesame"
    assert health.model == "sesame/csm-1b"


def test_bearer_token_is_sent_but_not_exposed() -> None:
    seen: list[str] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request.headers.get("Authorization", ""))
        return httpx.Response(200, json={"available": False, "detail": "gate closed"})

    service = SesameHTTPService(
        Settings(sesame_service_token="local-only-token"),
        client=httpx.AsyncClient(transport=httpx.MockTransport(handler)),
    )
    health = asyncio.run(service.check_health())
    assert seen == ["Bearer local-only-token"]
    assert "local-only-token" not in health.detail


def test_health_fails_closed_on_connection_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused")

    health = asyncio.run(_service(handler).check_health())
    assert health.available is False
    assert "unavailable" in health.detail


def test_synthesize_refuses_when_service_is_not_available() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"available": False, "detail": "gate closed"})

    service = _service(handler)
    with pytest.raises(TTSServiceError, match="gate closed"):
        asyncio.run(service.synthesize("hello"))


def test_synthesize_returns_wav_bytes() -> None:
    wav = _wav()

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/health":
            return httpx.Response(200, json={"available": True, "detail": "ok"})
        assert request.url.path == "/synthesize"
        return httpx.Response(200, content=wav, headers={"Content-Type": "audio/wav"})

    result = asyncio.run(_service(handler).synthesize("hello"))
    assert result.audio == wav
    assert result.content_type == "audio/wav"
    assert result.provider == "sesame"


def test_synthesize_rejects_non_wav_payload() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/health":
            return httpx.Response(200, json={"available": True, "detail": "ok"})
        return httpx.Response(200, content=b"not audio")

    with pytest.raises(TTSServiceError, match="WAV"):
        asyncio.run(_service(handler).synthesize("hello"))


def test_synthesize_maps_service_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/health":
            return httpx.Response(200, json={"available": True, "detail": "ok"})
        return httpx.Response(503, json={"error": "generation gate closed"})

    with pytest.raises(TTSServiceError, match="HTTP 503"):
        asyncio.run(_service(handler).synthesize("hello"))


def test_tts_endpoint_requires_authentication(client) -> None:
    assert client.post("/api/v1/tts/synthesize", json={"text": "hello"}).status_code == 401


def test_tts_endpoint_fails_closed_without_sesame_evidence(client) -> None:
    email = f"tts-{uuid.uuid4().hex[:10]}@example.test"
    registered = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "a-long-test-password", "display_name": "TTS"},
    )
    assert registered.status_code == 201, registered.text
    response = client.post("/api/v1/tts/synthesize", json={"text": "hello"})
    assert response.status_code == 503, response.text
    assert "No verified speech generation provider" in response.json()["detail"]
    assert client.post("/api/v1/tts/synthesize", json={"text": ""}).status_code == 422
