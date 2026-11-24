"""Runtime-neutral text-to-speech contract for NAI.

This module defines *NAI's* interface. It does not assume that Sesame CSM
natively provides any of these methods. Concrete adapters translate between
this contract and the real engine API.
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True, slots=True)
class VoiceConfig:
    """Engine-neutral voice settings."""

    voice_id: str | None = None
    speaker: int = 0
    language: str = "en"
    speed: float = 1.0
    context_segments: tuple[Any, ...] = field(default_factory=tuple)
    max_audio_length_ms: int = 10_000


@dataclass(frozen=True, slots=True)
class AudioResult:
    """Generated audio plus measurable generation metadata."""

    audio: bytes
    content_type: str
    sample_rate: int
    generation_ms: float
    request_id: str | None = None
    metadata: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class Capabilities:
    """What an adapter has actually verified, not what is hoped for."""

    local_inference: bool = False
    supports_voice_conditioning: bool = False
    supports_audio_context: bool = False
    supported_languages: tuple[str, ...] = ()
    max_text_length: int | None = None
    notes: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class ResourceUsage:
    ram_mb: float | None = None
    gpu_memory_mb: float | None = None
    cpu_percent: float | None = None
    loaded_models: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class HealthStatus:
    available: bool
    status: str
    detail: str = ""


class TextToSpeechService(ABC):
    """Minimal interface the NAI backend depends on."""

    @abstractmethod
    async def generate_speech(
        self,
        text: str,
        voice_config: VoiceConfig | None = None,
        *,
        request_id: str | None = None,
        timeout_seconds: float | None = None,
    ) -> AudioResult:
        """Generate speech from text and return encoded audio bytes."""

    @abstractmethod
    async def check_health(self) -> HealthStatus:
        """Report whether the speech engine can serve requests."""

    @abstractmethod
    async def get_capabilities(self) -> Capabilities:
        """Report verified capabilities of the engine."""

    @abstractmethod
    async def get_resource_usage(self) -> ResourceUsage:
        """Report current resource usage where measurable."""


def chunk_text(text: str, max_chars: int = 600) -> tuple[str, ...]:
    """Split long assistant responses on sentence/word boundaries.

    This is an NAI-side helper for engines with a practical text limit. It
    does not imply that concatenation of independently generated chunks will
    sound continuous; that must be evaluated during SESAME-03.
    """

    if max_chars < 1:
        raise ValueError("max_chars must be positive")
    text = text.strip()
    if not text:
        return ()

    chunks: list[str] = []
    current = ""
    for word in text.split():
        # Split over-long tokens so every emitted chunk respects the limit.
        while len(word) > max_chars:
            if current:
                chunks.append(current)
                current = ""
            chunks.append(word[:max_chars])
            word = word[max_chars:]
        candidate = f"{current} {word}".strip()
        if len(candidate) <= max_chars:
            current = candidate
            continue
        if current:
            chunks.append(current)
        current = word
    if current:
        chunks.append(current)
    return tuple(chunks)
