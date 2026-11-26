"""Builds the configured wake-word provider.

Every provider is non-detecting in Phase 6. ``openwakeword`` is accepted as a
configuration value only so status can be reported honestly; it stays blocked
until a real ``hey nai`` model and runtime are installed and evaluated.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

from ... import config
from ...config import Settings
from .audio import validate_wake_word_audio
from .base import WakeWordEvaluationResult, WakeWordHealth, WakeWordService


def _runtime_specs() -> tuple[bool, bool]:
    """Check importability without importing or installing ML packages."""

    try:
        openwakeword = importlib.util.find_spec("openwakeword") is not None
        onnxruntime = importlib.util.find_spec("onnxruntime") is not None
    except (ImportError, ValueError):
        return False, False
    return openwakeword, onnxruntime


class DisabledWakeWordService(WakeWordService):
    provider_name = "none"

    def __init__(
        self,
        *,
        phrase: str,
        max_bytes: int,
        max_duration_seconds: float,
    ) -> None:
        self.phrase = phrase
        self.max_bytes = max_bytes
        self.max_duration_seconds = max_duration_seconds

    async def evaluate(
        self, audio: bytes, *, phrase: str | None = None
    ) -> WakeWordEvaluationResult:
        validated = validate_wake_word_audio(
            audio,
            max_bytes=self.max_bytes,
            max_duration_seconds=self.max_duration_seconds,
        )
        return WakeWordEvaluationResult(
            provider=self.provider_name,
            model=None,
            phrase=phrase or self.phrase,
            status="DISABLED",
            available=False,
            detected=False,
            confidence=None,
            detail=(
                "Wake word detection is disabled (NAI_WAKE_WORD_PROVIDER=none); "
                "no activation has been tested."
            ),
            audio_duration_seconds=validated.duration_seconds,
            sample_rate=validated.sample_rate,
            channels=validated.channels,
            elapsed_ms=0.0,
            metadata={
                "mock": False,
                "real_inference": False,
                "activation_tested": False,
                "false_alarm_rate_measured": False,
            },
        )

    async def check_health(self) -> WakeWordHealth:
        return WakeWordHealth(
            provider=self.provider_name,
            available=False,
            status="DISABLED",
            detail="Wake word detection is disabled; no activation has been tested.",
            model=None,
            phrase=self.phrase,
        )


class BlockedWakeWordService(WakeWordService):
    """Fail-closed openWakeWord candidate; never returns a detection."""

    provider_name = "openwakeword"

    def __init__(
        self,
        *,
        phrase: str,
        model_path: Path | None,
        threshold: float,
        max_bytes: int,
        max_duration_seconds: float,
    ) -> None:
        self.phrase = phrase
        self.model_path = model_path
        self.threshold = threshold
        self.max_bytes = max_bytes
        self.max_duration_seconds = max_duration_seconds

    @property
    def model_name(self) -> str | None:
        return self.model_path.name if self.model_path is not None else None

    def _detail(self) -> str:
        installed, runtime = _runtime_specs()
        model_present = bool(self.model_path and self.model_path.is_file())
        blockers: list[str] = []
        if not installed:
            blockers.append("openWakeWord is not installed")
        if not runtime:
            blockers.append("onnxruntime is not available for this Python runtime")
        if not model_present:
            blockers.append("no local 'hey nai' model is present")
        blockers.append("no activation or false-alarm evaluation has been run")
        return "; ".join(blockers) + "."

    def _metadata(self) -> dict[str, object]:
        installed, runtime = _runtime_specs()
        return {
            "openwakeword_installed": installed,
            "onnxruntime_installed": runtime,
            "model_present": bool(self.model_path and self.model_path.is_file()),
            "threshold": self.threshold,
            "mock": False,
            "real_inference": False,
            "activation_tested": False,
            "false_alarm_rate_measured": False,
        }

    async def evaluate(
        self, audio: bytes, *, phrase: str | None = None
    ) -> WakeWordEvaluationResult:
        validated = validate_wake_word_audio(
            audio,
            max_bytes=self.max_bytes,
            max_duration_seconds=self.max_duration_seconds,
        )
        return WakeWordEvaluationResult(
            provider=self.provider_name,
            model=self.model_name,
            phrase=phrase or self.phrase,
            status="BLOCKED",
            available=False,
            detected=False,
            confidence=None,
            detail=self._detail(),
            audio_duration_seconds=validated.duration_seconds,
            sample_rate=validated.sample_rate,
            channels=validated.channels,
            elapsed_ms=0.0,
            metadata=self._metadata(),
        )

    async def check_health(self) -> WakeWordHealth:
        return WakeWordHealth(
            provider=self.provider_name,
            available=False,
            status="BLOCKED",
            detail=self._detail(),
            model=self.model_name,
            phrase=self.phrase,
            activation_tested=False,
            false_alarm_rate_measured=False,
        )


class MockWakeWordService(WakeWordService):
    """Deterministic offline provider for automated tests only.

    It deliberately never returns a positive detection: a mock cannot be
    evidence of wake-word activation or false-alarm behaviour.
    """

    provider_name = "mock"

    def __init__(
        self,
        *,
        phrase: str,
        max_bytes: int,
        max_duration_seconds: float,
    ) -> None:
        self.phrase = phrase
        self.max_bytes = max_bytes
        self.max_duration_seconds = max_duration_seconds

    async def evaluate(
        self, audio: bytes, *, phrase: str | None = None
    ) -> WakeWordEvaluationResult:
        validated = validate_wake_word_audio(
            audio,
            max_bytes=self.max_bytes,
            max_duration_seconds=self.max_duration_seconds,
        )
        return WakeWordEvaluationResult(
            provider=self.provider_name,
            model="offline-test",
            phrase=phrase or self.phrase,
            status="MOCK",
            available=True,
            detected=False,
            confidence=None,
            detail="Deterministic offline test provider; not real wake word detection.",
            audio_duration_seconds=validated.duration_seconds,
            sample_rate=validated.sample_rate,
            channels=validated.channels,
            elapsed_ms=1.0,
            metadata={
                "mock": True,
                "real_inference": False,
                "activation_tested": False,
                "false_alarm_rate_measured": False,
            },
        )

    async def check_health(self) -> WakeWordHealth:
        return WakeWordHealth(
            provider=self.provider_name,
            available=True,
            status="MOCK",
            detail="Deterministic offline test provider; not real wake word detection.",
            model="offline-test",
            phrase=self.phrase,
        )


def create_wake_word_service(settings: Settings) -> WakeWordService:
    common = {
        "phrase": settings.wake_word_phrase,
        "max_bytes": settings.wake_word_max_upload_bytes,
        "max_duration_seconds": settings.wake_word_max_duration_seconds,
    }
    if settings.wake_word_provider == "mock":
        return MockWakeWordService(**common)
    if settings.wake_word_provider == "openwakeword":
        return BlockedWakeWordService(
            **common,
            model_path=config.resolve_project_path(settings.wake_word_model_path),
            threshold=settings.wake_word_threshold,
        )
    return DisabledWakeWordService(**common)
