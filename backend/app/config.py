"""Central configuration. All deployment-specific values come from the environment."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[2]


def resolve_project_path(value: str) -> Path:
    """Resolve runtime paths relative to the repository root, never the CWD."""

    path = Path(value).expanduser()
    return path if path.is_absolute() else (PROJECT_ROOT / path).resolve()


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
    # Phase 11: optional per-language Ollama tags. Qwen3 remains the default
    # until a challenger passes a real evaluation.
    llm_models_by_language: str = "{}"
    ollama_timeout_seconds: float = 600.0
    # Thinking-capable models can generate long hidden reasoning. Cap total
    # generation so a single request cannot occupy the CPU indefinitely.
    ollama_max_tokens: int = 1024

    session_cookie_name: str = "nai_session"
    session_ttl_hours: int = 24
    cookie_secure: bool = False
    # Phase 9 bootstrap: comma-separated emails promoted to admin on
    # registration/login. Never exposed through health or API responses.
    bootstrap_admin_emails: str = ""

    auth_rate_limit: int = 10
    auth_rate_window_seconds: int = 60

    tts_provider: str = "none"
    sesame_service_url: str = "http://127.0.0.1:9010"
    sesame_timeout_seconds: float = 60.0
    sesame_service_token: str = ""

    stt_provider: Literal["whisper_cpp", "mock", "none"] = "whisper_cpp"
    whisper_cli_path: str = "third_party/whispercpp/bin/whisper-cli.exe"
    whisper_model_path: str = "third_party/whispercpp/models/ggml-base.en.bin"
    whisper_timeout_seconds: float = 120.0
    whisper_threads: int = 4
    stt_language: str = "en"
    # Only codes with locally verified ASR evidence may be used for automatic
    # routing. Manual selection is always honoured but marked unverified.
    stt_verified_languages: str = "en"
    stt_max_upload_bytes: int = 12 * 1024 * 1024
    stt_max_duration_seconds: float = 30.0
    stt_max_concurrent: int = 1
    stt_queue_timeout_seconds: float = 5.0
    stt_rate_limit: int = 20
    stt_rate_window_seconds: int = 60

    # Phase 6 wake word. Discovery-first: "none" is the default and no
    # provider in this phase may claim activation or false-alarm evidence.
    wake_word_provider: Literal["none", "mock", "openwakeword"] = "none"
    wake_word_phrase: str = "hey nai"
    wake_word_model_path: str = "data/models/openwakeword/hey_nai.onnx"
    wake_word_threshold: float = 0.5
    wake_word_max_upload_bytes: int = 2 * 1024 * 1024
    wake_word_max_duration_seconds: float = 5.0
    wake_word_rate_limit: int = 10
    wake_word_rate_window_seconds: int = 60

    # Phase 8 task engine: bounded explicit-confirmation queue.
    task_max_pending: int = 10

    # Phase 11 secure model management. Downloads are operator-driven and
    # constrained to an exact allow-list; these are hard ceilings.
    model_root: str = "data/models"
    model_max_download_bytes: int = 4 * 1024 * 1024 * 1024
    model_min_free_bytes: int = 512 * 1024 * 1024

    @model_validator(mode="after")
    def validate_runtime_limits(self) -> "Settings":
        positive = {
            "ollama_timeout_seconds": self.ollama_timeout_seconds,
            "ollama_max_tokens": self.ollama_max_tokens,
            "auth_rate_limit": self.auth_rate_limit,
            "auth_rate_window_seconds": self.auth_rate_window_seconds,
            "sesame_timeout_seconds": self.sesame_timeout_seconds,
            "stt_max_upload_bytes": self.stt_max_upload_bytes,
            "stt_max_duration_seconds": self.stt_max_duration_seconds,
            "stt_max_concurrent": self.stt_max_concurrent,
            "stt_queue_timeout_seconds": self.stt_queue_timeout_seconds,
            "stt_rate_limit": self.stt_rate_limit,
            "stt_rate_window_seconds": self.stt_rate_window_seconds,
            "whisper_timeout_seconds": self.whisper_timeout_seconds,
            "whisper_threads": self.whisper_threads,
            "task_max_pending": self.task_max_pending,
            "model_max_download_bytes": self.model_max_download_bytes,
            "model_min_free_bytes": self.model_min_free_bytes,
            "wake_word_max_upload_bytes": self.wake_word_max_upload_bytes,
            "wake_word_max_duration_seconds": self.wake_word_max_duration_seconds,
            "wake_word_rate_limit": self.wake_word_rate_limit,
            "wake_word_rate_window_seconds": self.wake_word_rate_window_seconds,
        }
        for name, value in positive.items():
            if value <= 0:
                raise ValueError(f"{name} must be positive")
        if not 0 < self.wake_word_threshold <= 1:
            raise ValueError("wake_word_threshold must be between 0 and 1")
        if not self.wake_word_phrase.strip():
            raise ValueError("wake_word_phrase cannot be blank")
        return self

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def stt_verified_language_set(self) -> frozenset[str]:
        from .services.language import normalise_language

        codes = set()
        for item in self.stt_verified_languages.split(","):
            item = item.strip()
            if not item:
                continue
            code = normalise_language(item)
            if code is not None:
                codes.add(code)
        return frozenset(codes)

    @property
    def bootstrap_admin_email_set(self) -> frozenset[str]:
        return frozenset(
            item.strip().lower()
            for item in self.bootstrap_admin_emails.split(",")
            if item.strip()
        )

    def require_production_secrets(self) -> None:
        if self.env.lower() != "production":
            return
        if self.secret_key.startswith("dev-only"):
            raise RuntimeError("NAI_SECRET_KEY must be overridden in production")
        if self.ai_provider == "mock":
            raise RuntimeError("NAI_AI_PROVIDER=mock is not allowed in production")
        if self.stt_provider != "whisper_cpp":
            raise RuntimeError("Production requires NAI_STT_PROVIDER=whisper_cpp")
        if self.wake_word_provider == "mock":
            raise RuntimeError("NAI_WAKE_WORD_PROVIDER=mock is not allowed in production")

    def public_dict(self) -> dict[str, object]:
        """Values safe to expose on a status endpoint."""

        return {
            "environment": self.env,
            "version": self.app_version,
            "ai_provider": self.ai_provider,
            "configured_model": self.ollama_model if self.ai_provider == "ollama" else "mock",
            "tts_provider": self.tts_provider,
            "stt_provider": self.stt_provider,
            "stt_model": Path(self.whisper_model_path).stem.removeprefix("ggml-")
            if self.stt_provider == "whisper_cpp"
            else self.stt_provider,
            "wake_word_provider": self.wake_word_provider,
            "wake_word_phrase": self.wake_word_phrase,
            "wake_word_model": Path(self.wake_word_model_path).stem
            if self.wake_word_provider == "openwakeword"
            else self.wake_word_provider,
        }


@lru_cache
def get_settings() -> Settings:
    return Settings()
