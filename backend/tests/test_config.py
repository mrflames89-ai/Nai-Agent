"""Configuration safety tests."""

import pytest

from backend.app.config import Settings


def test_production_rejects_mock_provider() -> None:
    settings = Settings(env="production", secret_key="production-secret-key")
    with pytest.raises(RuntimeError, match="mock is not allowed"):
        settings.require_production_secrets()


def test_production_allows_ollama_provider() -> None:
    settings = Settings(
        env="production",
        secret_key="production-secret-key",
        ai_provider="ollama",
        stt_provider="whisper_cpp",
    )
    settings.require_production_secrets()


def test_production_rejects_mock_speech_provider() -> None:
    settings = Settings(
        env="production",
        secret_key="production-secret-key",
        ai_provider="ollama",
        stt_provider="mock",
    )
    with pytest.raises(RuntimeError, match="Production requires"):
        settings.require_production_secrets()


@pytest.mark.parametrize(
    "field",
    [
        "ollama_timeout_seconds",
        "ollama_max_tokens",
        "auth_rate_limit",
        "auth_rate_window_seconds",
        "sesame_timeout_seconds",
        "stt_max_upload_bytes",
        "stt_max_duration_seconds",
        "stt_max_concurrent",
        "stt_queue_timeout_seconds",
        "stt_rate_limit",
        "stt_rate_window_seconds",
        "whisper_timeout_seconds",
        "whisper_threads",
        "task_max_pending",
        "model_max_download_bytes",
        "model_min_free_bytes",
        "wake_word_max_upload_bytes",
        "wake_word_max_duration_seconds",
        "wake_word_rate_limit",
        "wake_word_rate_window_seconds",
    ],
)
@pytest.mark.parametrize("value", [0, -1])
def test_runtime_limits_reject_non_positive_values(field: str, value: int) -> None:
    with pytest.raises(ValueError, match=f"{field} must be positive"):
        Settings(**{field: value})
