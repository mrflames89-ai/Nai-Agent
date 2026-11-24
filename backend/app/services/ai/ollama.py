"""Ollama adapter for local LLM inference.

Ollama is contacted server-side only and never exposed to the LAN by NAI.
Connection, timeout, HTTP, and model-availability failures are translated into
``AIServiceError`` so the gateway never leaks raw transport internals.
"""

from __future__ import annotations

import json
import time
from collections.abc import AsyncIterator, Sequence

import httpx

from .base import AIService, AIServiceError, ChatMessage, GenerationResult, ServiceHealth


class OllamaAIService(AIService):
    provider_name = "ollama"

    def __init__(
        self,
        base_url: str,
        model: str,
        timeout_seconds: float,
        max_tokens: int = 1024,
    ) -> None:
        if timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
        if max_tokens <= 0:
            raise ValueError("max_tokens must be positive")
        self.base_url = base_url.rstrip("/")
        self.model = model
        self.timeout_seconds = timeout_seconds
        self.max_tokens = max_tokens
        # A short connect timeout avoids hanging when the local service is down;
        # the total timeout covers long CPU-only generations.
        timeout = httpx.Timeout(timeout_seconds, connect=min(5.0, timeout_seconds))
        self._client = httpx.AsyncClient(base_url=self.base_url, timeout=timeout)

    def _payload(
        self,
        messages: Sequence[ChatMessage],
        *,
        model: str | None,
        max_tokens: int | None,
        stream: bool,
    ) -> dict[str, object]:
        options: dict[str, object] = {
            "num_predict": max_tokens if max_tokens is not None else self.max_tokens
        }
        return {
            "model": model or self.model,
            "messages": [{"role": message.role, "content": message.content} for message in messages],
            "stream": stream,
            "options": options,
        }

    @staticmethod
    def _raise_for_body_error(body: object) -> None:
        if not isinstance(body, dict):
            raise AIServiceError("Ollama returned an unexpected response body")
        error = body.get("error")
        if error:
            raise AIServiceError(f"Ollama reported an error: {str(error)[:300]}")

    @staticmethod
    def _content_of(body: object) -> str:
        if not isinstance(body, dict):
            return ""
        message = body.get("message")
        if not isinstance(message, dict):
            return ""
        return str(message.get("content", ""))

    def _transport_error(self, exc: httpx.HTTPError, operation: str) -> AIServiceError:
        if isinstance(exc, httpx.TimeoutException):
            return AIServiceError(
                f"Ollama {operation} timed out after {self.timeout_seconds:g}s",
            )
        if isinstance(exc, httpx.ConnectError):
            return AIServiceError(
                "Ollama is unreachable. Confirm the service is running on loopback.",
            )
        if isinstance(exc, httpx.HTTPStatusError):
            status = exc.response.status_code
            snippet = exc.response.text[:200].replace("\n", " ")
            return AIServiceError(f"Ollama {operation} failed with HTTP {status}: {snippet}")
        return AIServiceError(f"Ollama {operation} failed ({type(exc).__name__})")

    async def generate(
        self,
        messages: Sequence[ChatMessage],
        *,
        model: str | None = None,
        max_tokens: int | None = None,
    ) -> GenerationResult:
        start = time.perf_counter()
        try:
            response = await self._client.post(
                "/api/chat",
                json=self._payload(messages, model=model, max_tokens=max_tokens, stream=False),
            )
        except httpx.HTTPError as exc:
            raise self._transport_error(exc, "generation request") from exc
        try:
            body = response.json()
        except ValueError as exc:
            raise AIServiceError("Ollama returned a non-JSON generation response") from exc
        self._raise_for_body_error(body)
        if not response.is_success:
            raise self._transport_error(
                httpx.HTTPStatusError(
                    f"HTTP {response.status_code}",
                    request=response.request,
                    response=response,
                ),
                "generation request",
            )
        return GenerationResult(
            text=self._content_of(body),
            provider=self.provider_name,
            model=str(body.get("model") or model or self.model)
            if isinstance(body, dict)
            else str(model or self.model),
            elapsed_ms=(time.perf_counter() - start) * 1000,
        )

    async def stream(
        self,
        messages: Sequence[ChatMessage],
        *,
        model: str | None = None,
        max_tokens: int | None = None,
    ) -> AsyncIterator[str]:
        try:
            async with self._client.stream(
                "POST",
                "/api/chat",
                json=self._payload(messages, model=model, max_tokens=max_tokens, stream=True),
            ) as response:
                if not response.is_success:
                    await response.aread()
                    self._raise_for_body_error(response.json() if response.headers.get(
                        "content-type", ""
                    ).startswith("application/json") else {})
                    response.raise_for_status()
                async for line in response.aiter_lines():
                    if not line.strip():
                        continue
                    try:
                        body = json.loads(line)
                    except json.JSONDecodeError as exc:
                        raise AIServiceError("Ollama returned a malformed stream event") from exc
                    self._raise_for_body_error(body)
                    delta = self._content_of(body)
                    if delta:
                        yield str(delta)
        except AIServiceError:
            raise
        except httpx.HTTPError as exc:
            raise self._transport_error(exc, "stream") from exc

    async def check_health(self) -> ServiceHealth:
        try:
            response = await self._client.get("/api/tags")
        except httpx.HTTPError as exc:
            detail = str(self._transport_error(exc, "health check"))
            return ServiceHealth(available=False, detail=detail, model=self.model)
        try:
            body = response.json()
        except ValueError:
            return ServiceHealth(
                available=False,
                detail="Ollama returned a non-JSON health response.",
                model=self.model,
            )
        if not response.is_success:
            return ServiceHealth(
                available=False,
                detail=f"Ollama health check returned HTTP {response.status_code}.",
                model=self.model,
            )
        models = body.get("models", []) if isinstance(body, dict) else []
        names = [
            str(item.get("name", ""))
            for item in models
            if isinstance(item, dict)
        ]
        requested = self.model
        base = requested.split(":", 1)[0]
        # An explicit tag must match exactly; a bare base name may match any
        # locally installed variant of that family.
        found = any(
            name == requested if ":" in requested else name.split(":", 1)[0] == base
            for name in names
        )
        if found:
            return ServiceHealth(
                available=True,
                detail=f"Ollama reachable; model {self.model} is present.",
                model=self.model,
            )
        return ServiceHealth(
            available=False,
            detail=f"Ollama reachable but model {self.model} was not found.",
            model=self.model,
        )

    async def aclose(self) -> None:
        await self._client.aclose()
