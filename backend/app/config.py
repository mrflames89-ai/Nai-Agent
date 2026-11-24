"""Central configuration. All deployment-specific values come from the environment."""

from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="NAI_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    env: str = "development"
    app_version: str = "0.1.0"
    secret_key: str = Field(
        default="dev-only-secret-change-me",
        min_length=16,
        description="Signing/CSRF-ready secret; must be overridden in deployment",
    )
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    database_url: str = "sqlite+aiosqlite:///./data/nai.db"

    ai_provider: Literal["ollama", "mock"] = "mock"
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "qwen3:4b"
    ollama_timeout_seconds: float = 600.0
    # Thinking-capable models can generate long hidden reasoning. Cap total
    # generation so a single request cannot occupy the CPU indefinitely.
    ollama_max_tokens: int = 1024

    session_cookie_name: str = "nai_session"
    session_ttl_hours: int = 24
    cookie_secure: bool = False

    auth_rate_limit: int = 10
    auth_rate_window_seconds: int = 60

    tts_provider: str = "none"
    sesame_service_url: str = "http://127.0.0.1:9010"
    sesame_timeout_seconds: float = 60.0

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    def require_production_secrets(self) -> None:
        if self.env.lower() != "production":
            return
        if self.secret_key.startswith("dev-only"):
            raise RuntimeError("NAI_SECRET_KEY must be overridden in production")
        if self.ai_provider == "mock":
            raise RuntimeError("NAI_AI_PROVIDER=mock is not allowed in production")

    def public_dict(self) -> dict[str, object]:
        """Values safe to expose on a status endpoint."""

        return {
            "environment": self.env,
            "version": self.app_version,
            "ai_provider": self.ai_provider,
            "configured_model": self.ollama_model if self.ai_provider == "ollama" else "mock",
            "tts_provider": self.tts_provider,
        }


@lru_cache
def get_settings() -> Settings:
    return Settings()
