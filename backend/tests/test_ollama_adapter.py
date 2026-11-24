"""Ollama adapter tests with a mocked HTTP transport (no Ollama needed)."""

from __future__ import annotations

import asyncio
import json

import httpx

from backend.app.services.ai.base import AIServiceError, ChatMessage
from backend.app.services.ai.ollama import OllamaAIService


def test_generate_parses_ollama_response() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        assert json.loads(request.content)["stream"] is False
        return httpx.Response(
            200,
            json={"model": "qwen3:4b", "message": {"content": "Hello from Ollama."}},
        )

    service = OllamaAIService("http://127.0.0.1:11434", "qwen3:4b", 5)
    service._client = httpx.AsyncClient(
        base_url="http://127.0.0.1:11434", transport=httpx.MockTransport(handler)
    )
    result = asyncio.run(service.generate([ChatMessage(role="user", content="Hi")]))
    assert result.text == "Hello from Ollama."
    assert result.provider == "ollama"


def test_stream_parses_ndjson_deltas() -> None:
    payload = "\n".join(
        [
            json.dumps({"message": {"content": "Hel"}}),
            json.dumps({"message": {"content": "lo"}}),
            json.dumps({"done": True}),
        ]
    )

    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, text=payload)

    service = OllamaAIService("http://127.0.0.1:11434", "qwen3:4b", 5)
    service._client = httpx.AsyncClient(
        base_url="http://127.0.0.1:11434", transport=httpx.MockTransport(handler)
    )

    async def collect() -> str:
        return "".join(
            [
                delta
                async for delta in service.stream([ChatMessage(role="user", content="Hi")])
            ]
        )

    assert asyncio.run(collect()) == "Hello"


def test_error_payload_raises_service_error() -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        return httpx.Response(200, json={"error": "model not found"})

    service = OllamaAIService("http://127.0.0.1:11434", "qwen3:4b", 5)
    service._client = httpx.AsyncClient(
        base_url="http://127.0.0.1:11434", transport=httpx.MockTransport(handler)
    )
    try:
        asyncio.run(service.generate([]))
    except AIServiceError as exc:
        assert "model not found" in str(exc)
    else:
        raise AssertionError("Expected AIServiceError")
