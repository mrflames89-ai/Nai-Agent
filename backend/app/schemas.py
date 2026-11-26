"""Pydantic request/response models for the public API."""

from __future__ import annotations

import re
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

_EMAIL = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")
_MEMORY_TYPES = frozenset({"fact", "preference", "instruction", "note"})
UserRole = Literal["user", "admin"]
WakeWordStatus = Literal["DISABLED", "BLOCKED", "MOCK", "TESTED", "VERIFIED"]


def _normalise_memory_type(value: str) -> str:
    value = value.strip().lower()
    if value not in _MEMORY_TYPES:
        raise ValueError("memory_type must be one of: fact, preference, instruction, note")
    return value


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class RegisterRequest(BaseModel):
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=12, max_length=128)
    display_name: str = Field(min_length=1, max_length=100)

    @field_validator("email")
    @classmethod
    def normalise_email(cls, value: str) -> str:
        value = value.strip().lower()
        if not _EMAIL.match(value):
            raise ValueError("invalid email address")
        return value

    @field_validator("display_name")
    @classmethod
    def trim_name(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("display_name cannot be blank")
        return value


class LoginRequest(BaseModel):
    email: str = Field(min_length=5, max_length=255)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("email")
    @classmethod
    def normalise_email(cls, value: str) -> str:
        return value.strip().lower()


class UserPublic(ORMModel):
    id: str
    email: str
    display_name: str
    role: UserRole
    created_at: datetime


class AdminUserRead(ORMModel):
    id: str
    email: str
    display_name: str
    role: UserRole
    is_active: bool
    created_at: datetime


class AdminUserUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    role: UserRole | None = None
    is_active: bool | None = None

    @model_validator(mode="after")
    def require_at_least_one_field(self) -> "AdminUserUpdate":
        if not self.model_fields_set:
            raise ValueError("at least one field must be provided")
        if "role" in self.model_fields_set and self.role is None:
            raise ValueError("role cannot be null")
        if "is_active" in self.model_fields_set and self.is_active is None:
            raise ValueError("is_active cannot be null")
        return self


class SessionRead(BaseModel):
    id: str
    created_at: datetime
    expires_at: datetime
    revoked_at: datetime | None
    is_current: bool


class AuthResponse(UserPublic):
    """User plus the opaque session token for non-cookie clients.

    The HTTP-only cookie is still set. Cross-origin browser clients use the
    token explicitly with an Authorization header.
    """

    access_token: str


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=8_000)
    conversation_id: str | None = Field(default=None, max_length=32)
    # Phase 11: optional language hint used only for per-language LLM routing.
    language: str | None = Field(default=None, max_length=32)

    @field_validator("message")
    @classmethod
    def validate_message(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("message cannot be blank")
        return value


class ChatResponse(BaseModel):
    conversation_id: str
    message_id: str
    content: str
    model: str
    provider: str
    elapsed_ms: float


class ConversationSummary(ORMModel):
    id: str
    title: str
    created_at: datetime
    updated_at: datetime


class MessageRead(ORMModel):
    id: str
    role: str
    content: str
    created_at: datetime


class HealthResponse(BaseModel):
    status: str
    checks: dict[str, str]
    configuration: dict[str, object]


class AIHealthResponse(BaseModel):
    provider: str
    available: bool
    detail: str
    model: str | None = None


class TranscriptionResponse(BaseModel):
    text: str
    provider: str
    model: str
    language: str
    audio_duration_seconds: float
    elapsed_ms: float
    real_time_factor: float | None = None
    language_source: str = "configured"
    language_verified: bool = False
    fallback_reason: str | None = None
    detected_language: str | None = None
    code_switch_suspected: bool = False
    diacritics_present: bool = False
    normalisation: str = "none; diacritics preserved"


class STTHealthResponse(BaseModel):
    provider: str | None
    available: bool
    detail: str
    model: str | None = None


class TTSHealthResponse(BaseModel):
    provider: str
    available: bool
    detail: str
    model: str | None = None


class WakeWordHealthResponse(BaseModel):
    provider: str
    available: bool
    status: WakeWordStatus
    detail: str
    model: str | None = None
    phrase: str | None = None
    activation_tested: bool = False
    false_alarm_rate_measured: bool = False


class WakeWordEvaluationResponse(BaseModel):
    provider: str
    model: str | None
    phrase: str
    status: WakeWordStatus
    available: bool
    detected: bool
    confidence: float | None = None
    detail: str
    audio_duration_seconds: float
    sample_rate: int
    channels: int
    elapsed_ms: float
    activation_tested: bool = False
    false_alarm_rate_measured: bool = False
    metadata: dict[str, Any] = Field(default_factory=dict)


class LanguageRead(BaseModel):
    code: str
    name: str
    aliases: list[str]
    asr_status: str
    llm_status: str
    tts_status: str
    lid_status: str


class ASRRouteRead(BaseModel):
    language: str
    source: str
    verified: bool
    fallback_reason: str | None = None


class LanguageCatalogRead(BaseModel):
    languages: list[LanguageRead]
    asr_route: ASRRouteRead
    configured_language: str
    verified_asr_languages: list[str]
    llm_models_by_language: dict[str, str]
    default_llm_model: str
    notes: list[str]


class ModelStatusRead(BaseModel):
    id: str
    name: str
    provider: str
    identifier: str
    version: str
    task: str
    languages: list[str]
    source: str
    license: str
    size_bytes: int | None
    ram_gb: float | None
    gpu_required: bool
    install_status: str
    verification_status: str
    limitations: str
    runtime: str
    dependency_spec: str
    file_count: int
    hashed_file_count: int = 0
    loaded: bool = False
    updated_at: float | None = None
    files_verified: int = 0


class RuntimeActionRead(BaseModel):
    action: str
    artifact: str
    result: dict[str, object]


MemoryType = Literal["fact", "preference", "instruction", "note"]
ThemeName = Literal["system", "light", "dark"]


class MemoryCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content: str = Field(min_length=1, max_length=8_000)
    memory_type: MemoryType = "note"
    source_message_id: str | None = Field(default=None, max_length=32)

    @field_validator("content")
    @classmethod
    def validate_content(cls, value: str) -> str:
        value = value.strip()
        if not value:
            raise ValueError("content cannot be blank")
        return value

    @field_validator("memory_type", mode="before")
    @classmethod
    def normalise_memory_type(cls, value: object) -> object:
        if isinstance(value, str):
            return _normalise_memory_type(value)
        return value


class MemoryUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    content: str | None = Field(default=None, min_length=1, max_length=8_000)
    memory_type: MemoryType | None = None
    source_message_id: str | None = Field(default=None, max_length=32)

    @field_validator("content")
    @classmethod
    def validate_content(cls, value: str | None) -> str | None:
        if value is None:
            return None
        value = value.strip()
        if not value:
            raise ValueError("content cannot be blank")
        return value

    @field_validator("memory_type", mode="before")
    @classmethod
    def normalise_memory_type(cls, value: object) -> object:
        if value is None:
            return None
        if isinstance(value, str):
            return _normalise_memory_type(value)
        return value

    @model_validator(mode="after")
    def require_at_least_one_field(self) -> "MemoryUpdate":
        if not self.model_fields_set:
            raise ValueError("at least one field must be provided")
        if "content" in self.model_fields_set and self.content is None:
            raise ValueError("content cannot be null")
        if "memory_type" in self.model_fields_set and self.memory_type is None:
            raise ValueError("memory_type cannot be null")
        return self


class MemoryRead(ORMModel):
    id: str
    memory_type: str
    content: str
    source_message_id: str | None = None
    created_at: datetime


class UserSettingsRead(ORMModel):
    theme: str
    preferred_voice: str | None = None
    memory_enabled: bool
    microphone_enabled: bool
    audio_storage_enabled: bool
    retention_days: int


class UserSettingsUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    theme: ThemeName | None = None
    memory_enabled: bool | None = None
    retention_days: int | None = Field(default=None, ge=1, le=3650)

    @model_validator(mode="after")
    def require_at_least_one_field(self) -> "UserSettingsUpdate":
        if not self.model_fields_set:
            raise ValueError("at least one field must be provided")
        if "theme" in self.model_fields_set and self.theme is None:
            raise ValueError("theme cannot be null")
        if "memory_enabled" in self.model_fields_set and self.memory_enabled is None:
            raise ValueError("memory_enabled cannot be null")
        if "retention_days" in self.model_fields_set and self.retention_days is None:
            raise ValueError("retention_days cannot be null")
        return self


class MemoryBulkResult(BaseModel):
    deleted: int


class MemoryPurgeResult(MemoryBulkResult):
    retention_days: int


class ToolParameterRead(BaseModel):
    type: str
    required: bool
    description: str


class ToolDefinitionRead(BaseModel):
    name: str
    description: str
    requires_confirmation: bool
    parameters: dict[str, ToolParameterRead]


class ToolCatalogRead(BaseModel):
    tools: list[ToolDefinitionRead]


class TaskCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    tool: str = Field(min_length=1, max_length=64)
    arguments: dict[str, Any] = Field(default_factory=dict)


class TaskConfirm(BaseModel):
    model_config = ConfigDict(extra="forbid")

    confirm: Literal[True]


class TaskRead(ORMModel):
    id: str
    tool: str
    status: str
    requires_confirmation: bool
    result: dict[str, Any] | None = None
    created_at: datetime
    updated_at: datetime
