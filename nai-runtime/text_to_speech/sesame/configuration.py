"""Configuration for the future NAI Sesame service."""

from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class SesameConfig:
    service_url: str = "http://127.0.0.1:9010"
    timeout_seconds: float = 60.0
    device: str = "auto"
    sample_rate: int = 24_000
    max_audio_length_ms: int = 10_000
    no_torch_compile: bool = True
    model_checkpoint: str = "sesame/csm-1b"
    pinned_commit: str = "daed31e6d42cf71873999075de204fa37d2acec3"

    @classmethod
    def from_env(cls) -> "SesameConfig":
        defaults = cls()
        return cls(
            service_url=os.getenv("NAI_SESAME_SERVICE_URL", defaults.service_url),
            timeout_seconds=float(
                os.getenv("NAI_SESAME_TIMEOUT_SECONDS", str(defaults.timeout_seconds))
            ),
            no_torch_compile=os.getenv("NO_TORCH_COMPILE", "1") != "0",
        )

    def validate(self) -> None:
        if not self.service_url.startswith(("http://127.0.0.1", "http://localhost")):
            raise ValueError("Sesame service must be bound to loopback only")
        if self.timeout_seconds <= 0:
            raise ValueError("timeout_seconds must be positive")
        if self.max_audio_length_ms <= 0:
            raise ValueError("max_audio_length_ms must be positive")
