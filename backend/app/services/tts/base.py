"""Runtime-neutral TTS contract.

The gateway depends on this interface only. No implementation in this phase is
allowed to generate audio: Sesame CSM remains isolated in ``third_party/csm``
and non-generating until SESAME-02/03 pass with real audio.
"""

from __future__ import annotations

from dataclasses import dataclass


class TTSServiceError(Exception):
    """TTS provider configuration or availability failure."""


@dataclass(frozen=True, slots=True)
class TTSHealth:
    available: bool
    detail: str
    provider: str
    model: str | None = None


@dataclass(frozen=True, slots=True)
class TTSSynthesisResult:
    audio: bytes
    content_type: str
    provider: str
    model: str


class TTSService:
    @property
    def provider_name(self) -> str:
        raise NotImplementedError

    async def synthesize(self, text: str, *, language: str | None = None) -> TTSSynthesisResult:
        raise NotImplementedError

    async def check_health(self) -> TTSHealth:
        raise NotImplementedError
