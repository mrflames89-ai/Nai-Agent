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
