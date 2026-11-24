"""Runtime-neutral language model interface.

The gateway depends on this contract, never on Ollama-specific request shapes.
"""

from __future__ import annotations

from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass, field
from typing import Literal

Role = Literal["system", "user", "assistant"]


@dataclass(frozen=True, slots=True)
class ChatMessage:
    role: Role
    content: str


@dataclass(frozen=True, slots=True)
class GenerationResult:
    text: str
    provider: str
    model: str
    elapsed_ms: float
    metadata: dict[str, object] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class ServiceHealth:
    available: bool
    detail: str
    model: str | None = None


class AIServiceError(Exception):
    """Provider communication or generation failure."""


class AIService:
    @property
    def provider_name(self) -> str:
        raise NotImplementedError

    async def generate(
        self,
        messages: Sequence[ChatMessage],
        *,
        model: str | None = None,
        max_tokens: int | None = None,
    ) -> GenerationResult:
        raise NotImplementedError

    async def stream(
        self,
        messages: Sequence[ChatMessage],
        *,
        model: str | None = None,
        max_tokens: int | None = None,
    ) -> AsyncIterator[str]:
        """Yield text deltas. Implementations must be cancellable."""

        raise NotImplementedError
        yield ""  # pragma: no cover - makes this an async generator

    async def check_health(self) -> ServiceHealth:
        raise NotImplementedError


SYSTEM_PROMPT = (
    "You are NAI, a helpful, concise local assistant. Answer in clear English. "
    "You have no access to external systems unless a tool is explicitly provided."
)
