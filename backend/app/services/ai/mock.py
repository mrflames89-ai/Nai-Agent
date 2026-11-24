"""Deterministic offline provider used for development and automated tests.

This is not a language model. It exists so the full HTTP/WebSocket/persistence
path can be verified before Ollama is installed.
"""

from __future__ import annotations

import asyncio
import time
from collections.abc import AsyncIterator, Sequence

from .base import AIService, ChatMessage, GenerationResult, ServiceHealth


class MockAIService(AIService):
    provider_name = "mock"
    model_name = "mock-deterministic-v1"

    async def generate(
        self,
        messages: Sequence[ChatMessage],
        *,
        model: str | None = None,
        max_tokens: int | None = None,
    ) -> GenerationResult:
        start = time.perf_counter()
        text = self._response(messages)
        return GenerationResult(
            text=text,
            provider=self.provider_name,
            model=self.model_name,
            elapsed_ms=(time.perf_counter() - start) * 1000,
        )

    async def stream(
        self,
        messages: Sequence[ChatMessage],
        *,
        model: str | None = None,
        max_tokens: int | None = None,
    ) -> AsyncIterator[str]:
        for word in self._response(messages).split(" "):
            await asyncio.sleep(0)
            yield word + " "

    async def check_health(self) -> ServiceHealth:
        return ServiceHealth(
            available=True,
            detail="Deterministic offline provider; no local model is running.",
            model=self.model_name,
        )

    @staticmethod
    def _response(messages: Sequence[ChatMessage]) -> str:
        last_user = next(
            (message.content for message in reversed(messages) if message.role == "user"),
            "",
        )
        excerpt = last_user[:120]
        return (
            "This is NAI's offline test provider. I received: "
            f"{excerpt!r}. Local language-model inference is not active; "
            "install Ollama and set NAI_AI_PROVIDER=ollama for real responses."
        )
