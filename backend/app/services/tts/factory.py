"""TTS provider selection. Generation stays disabled in Phase 11."""

from __future__ import annotations

from ...config import Settings
from .base import TTSHealth, TTSService, TTSServiceError
from .sesame_http import SesameHTTPService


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
    """Return a loopback Sesame client only when explicitly configured.

    The remote service is itself fail-closed, so configuring this adapter does
    not enable generation. Invalid configuration falls back to the disabled
    provider rather than starting an unverified generator.
    """

    if settings.tts_provider == "sesame":
        try:
            return SesameHTTPService(settings)
        except TTSServiceError:
            return DisabledTTSService()
    # Fail closed: an unverified generator must never silently start serving audio.
    return DisabledTTSService()
