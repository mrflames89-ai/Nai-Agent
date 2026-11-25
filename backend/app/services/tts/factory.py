"""TTS provider selection. Generation stays disabled in Phase 11."""

from __future__ import annotations

from ...config import Settings
from .base import TTSHealth, TTSService, TTSServiceError


class DisabledTTSService(TTSService):
    provider_name = "none"

    async def synthesize(self, text: str, *, language: str | None = None) -> None:
        raise TTSServiceError(
            "No verified speech generation provider is enabled. "
            "Sesame CSM remains isolated and non-generating."
        )

    async def check_health(self) -> TTSHealth:
        return TTSHealth(
            available=False,
            detail=(
                "No verified TTS provider. Sesame CSM is isolated in third_party/csm and "
                "non-generating; no Nigerian-language audio has been evaluated locally."
            ),
            provider=self.provider_name,
        )


def create_tts_service(settings: Settings) -> TTSService:
    """Return a non-generating provider until a real evaluation passes."""

    if settings.tts_provider != "none":
        # Fail closed: an unverified generator must never silently start serving audio.
        return DisabledTTSService()
    return DisabledTTSService()
