"""Pydantic request/response models for the public API."""

from __future__ import annotations

import re
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, field_validator

_EMAIL = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")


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
    role: str
    created_at: datetime


class AuthResponse(UserPublic):
    """User plus the opaque session token for non-cookie clients.

    The HTTP-only cookie is still set. Cross-origin browser clients use the
    token explicitly with an Authorization header.
    """

    access_token: str


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=8_000)
    conversation_id: str | None = Field(default=None, max_length=32)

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


class STTHealthResponse(BaseModel):
    provider: str | None
    available: bool
    detail: str
    model: str | None = None
