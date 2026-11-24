"""Sesame CSM adapter implementing NAI's TTS contract.

This adapter is intentionally non-generating until SESAME-03 passes. It
reports honest status and verified capabilities from the official README.
"""

from __future__ import annotations

from ..base import AudioResult, Capabilities, HealthStatus, ResourceUsage, TextToSpeechService, VoiceConfig
from .client import SesameClient
from .configuration import SesameConfig
from .exceptions import SesameNotVerifiedError


class SesameAdapter(TextToSpeechService):
    def __init__(self, config: SesameConfig | None = None) -> None:
        self.config = config or SesameConfig.from_env()
        self._client = SesameClient(self.config)

    async def generate_speech(
        self,
        text: str,
        voice_config: VoiceConfig | None = None,
        *,
        request_id: str | None = None,
        timeout_seconds: float | None = None,
    ) -> AudioResult:
        raise SesameNotVerifiedError(
            "NAI has not verified Sesame CSM on this host. Run the official "
            "example (SESAME-03) before enabling speech generation."
        )

    async def check_health(self) -> HealthStatus:
        return HealthStatus(
            available=False,
            status="not_verified",
            detail=(
                f"Sesame CSM pinned at {self.config.pinned_commit}; official "
                "example not run, model weights not downloaded."
            ),
        )

    async def get_capabilities(self) -> Capabilities:
        return Capabilities(
            local_inference=True,
            supports_voice_conditioning=True,
            supports_audio_context=True,
            supported_languages=("en",),
            notes=(
                "Capabilities reflect official README/documentation only; not verified locally.",
                "Base model is not fine-tuned to a specific voice.",
                "Non-English performance is likely poor per official FAQ.",
                "Voice adaptation requires rights and explicit consent.",
            ),
        )

    async def get_resource_usage(self) -> ResourceUsage:
        return ResourceUsage(loaded_models=())
