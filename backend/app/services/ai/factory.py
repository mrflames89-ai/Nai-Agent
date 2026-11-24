"""Provider selection from configuration."""

from __future__ import annotations

from ...config import Settings
from .base import AIService
from .mock import MockAIService
from .ollama import OllamaAIService


def create_ai_service(settings: Settings) -> AIService:
    if settings.ai_provider == "mock":
        return MockAIService()
    if settings.ai_provider == "ollama":
        return OllamaAIService(
            base_url=settings.ollama_base_url,
            model=settings.ollama_model,
            timeout_seconds=settings.ollama_timeout_seconds,
            max_tokens=settings.ollama_max_tokens,
        )
    raise ValueError(f"Unsupported AI provider: {settings.ai_provider}")
