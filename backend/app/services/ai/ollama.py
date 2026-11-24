"""Ollama adapter for local LLM inference.

Ollama is contacted server-side only and never exposed to the LAN by NAI.
"""

from __future__ import annotations

import json
import time
from collections.abc import AsyncIterator, Sequence

import httpx

from .base import AIService, AIServiceError, ChatMessage, GenerationResult, ServiceHealth


class OllamaAIService(AIService):
    provider_name = "ollama"

    def __init__(self, base_url: str, model: str, timeout_seconds: float) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self._client = httpx.AsyncClient(base_url=self.base_url, timeout=timeout_seconds)

    def _payload(
        self,
        messages: Sequence[ChatMessage],
        *,
        model: str | None,
        max_tokens: int | None,
        stream: bool,
    ) -> dict[str, object]:
        options: dict[str, object] = {}
        if max_tokens is not None:
            options["num_predict"] = max_tokens
        return {
            "model": model or self.model,
            "messages": [{"role": message.role, "content": message.content} for message in messages],
            "stream": stream,
            "options": options,
        }

    @staticmethod
    def _raise_for_body_error(body: dict[str, object]) -> None:
        error = body.get("error")
        if error:
            raise AIServiceError(f"Ollama reported an error: {str(error)[:300]}")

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
            response.raise_for_status()
            body = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise AIServiceError(
                f"Ollama generation request failed ({type(exc).__name__})"
            ) from exc
        self._raise_for_body_error(body)
        text = str(body.get("message", {}).get("content", ""))
        return GenerationResult(
            text=text,
            provider=self.provider_name,
            model=str(body.get("model") or model or self.model),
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
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if not line.strip():
                        continue
                    try:
                        body = json.loads(line)
                    except json.JSONDecodeError as exc:
                        raise AIServiceError("Ollama returned a malformed stream event") from exc
                    self._raise_for_body_error(body)
                    delta = body.get("message", {}).get("content")
                    if delta:
                        yield str(delta)
        except httpx.HTTPError as exc:
            raise AIServiceError(f"Ollama stream failed ({type(exc).__name__})") from exc

    async def check_health(self) -> ServiceHealth:
        try:
            response = await self._client.get("/api/tags")
            response.raise_for_status()
            body = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            return ServiceHealth(
                available=False,
                detail=f"Ollama is unreachable ({type(exc).__name__}).",
                model=self.model,
            )
        names = [str(item.get("name", "")) for item in body.get("models", [])]
        wanted = self.model.split(":")[0]
        found = any(name == self.model or name.split(":")[0] == wanted for name in names)
        if found:
            return ServiceHealth(available=True, detail="Ollama reachable; model found.", model=self.model)
        return ServiceHealth(
            available=False,
            detail="Ollama reachable but the configured model was not found.",
            model=self.model,
        )

    async def aclose(self) -> None:
        await self._client.aclose()
