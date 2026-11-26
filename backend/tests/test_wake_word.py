"""Phase 6 wake-word tests: fail-closed providers and metadata-only evaluation."""

from __future__ import annotations

import asyncio
import json
import uuid

import pytest
from sqlalchemy import select

from backend.app.config import Settings
from backend.app.database import AsyncSessionLocal
from backend.app.models import AuditLog
from backend.app.services.wake_word.factory import create_wake_word_service
from backend.tests.test_speech import make_wav

PASSWORD = "a-long-wake-word-test-password"


def _register(client) -> str:
    email = f"wake-{uuid.uuid4().hex[:10]}@example.test"
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": PASSWORD, "display_name": "Wake Tester"},
    )
    assert response.status_code == 201, response.text
    return email


def test_disabled_factory_never_detects() -> None:
    service = create_wake_word_service(
        Settings(wake_word_provider="none", wake_word_phrase="hey nai")
    )
    result = asyncio.run(service.evaluate(make_wav()))
    assert result.status == "DISABLED"
    assert result.available is False
    assert result.detected is False
    assert result.confidence is None
    assert result.metadata["real_inference"] is False
    health = asyncio.run(service.check_health())
    assert health.status == "DISABLED"
    assert health.activation_tested is False


def test_openwakeword_candidate_is_blocked_without_fake_detection() -> None:
    service = create_wake_word_service(
        Settings(
            wake_word_provider="openwakeword",
            wake_word_model_path="data/models/openwakeword/hey_nai.onnx",
        )
    )
    result = asyncio.run(service.evaluate(make_wav()))
    assert result.status == "BLOCKED"
    assert result.available is False
    assert result.detected is False
    assert result.confidence is None
    assert "hey nai" in result.detail
    assert result.metadata["real_inference"] is False
    assert result.metadata["activation_tested"] is False
    assert result.metadata["false_alarm_rate_measured"] is False

    health = asyncio.run(service.check_health())
    assert health.status == "BLOCKED"
    assert health.available is False
    assert health.false_alarm_rate_measured is False


def test_mock_provider_cannot_report_activation() -> None:
    service = create_wake_word_service(Settings(wake_word_provider="mock"))
    result = asyncio.run(service.evaluate(make_wav()))
    assert result.status == "MOCK"
    assert result.detected is False
    assert result.confidence is None
    assert result.metadata["mock"] is True
    assert result.metadata["activation_tested"] is False


def test_production_rejects_mock_wake_word_provider() -> None:
    settings = Settings(
        env="production",
        secret_key="production-secret-key",
        ai_provider="ollama",
        stt_provider="whisper_cpp",
        wake_word_provider="mock",
    )
    with pytest.raises(RuntimeError, match="WAKE_WORD_PROVIDER=mock"):
        settings.require_production_secrets()


def test_wake_health_endpoint_reports_disabled_status(client) -> None:
    response = client.get("/api/v1/health/wake-word")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["provider"] == "none"
    assert body["status"] == "DISABLED"
    assert body["available"] is False
    assert body["activation_tested"] is False
    assert body["false_alarm_rate_measured"] is False


def test_general_health_exposes_honest_wake_configuration(client) -> None:
    body = client.get("/api/v1/health").json()
    assert body["checks"]["wake_word"] == "not_implemented"
    assert body["configuration"]["wake_word_provider"] == "none"
    assert body["configuration"]["wake_word_phrase"] == "hey nai"
    assert body["configuration"]["wake_word_model"] == "none"


def test_wake_evaluation_requires_authentication(client) -> None:
    response = client.post(
        "/api/v1/wake-word/evaluate",
        files={"audio": ("wake.wav", make_wav(), "audio/wav")},
    )
    assert response.status_code == 401


def test_wake_evaluation_validates_wav_and_reports_no_detection(client) -> None:
    _register(client)
    response = client.post(
        "/api/v1/wake-word/evaluate",
        files={"audio": ("wake.wav", make_wav(), "audio/wav")},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["status"] == "DISABLED"
    assert body["detected"] is False
    assert body["confidence"] is None
    assert body["activation_tested"] is False
    assert body["false_alarm_rate_measured"] is False
    assert body["audio_duration_seconds"] > 0

    assert client.post(
        "/api/v1/wake-word/evaluate",
        files={"audio": ("wake.mp3", make_wav(), "audio/mpeg")},
    ).status_code == 415
    assert client.post(
        "/api/v1/wake-word/evaluate",
        files={"audio": ("broken.wav", b"not a wav", "audio/wav")},
    ).status_code == 422
    long_wav = make_wav(6, rate=8_000)
    assert client.post(
        "/api/v1/wake-word/evaluate",
        files={"audio": ("long.wav", long_wav, "audio/wav")},
    ).status_code == 422


def test_wake_audit_contains_metadata_only(client) -> None:
    _register(client)
    response = client.post(
        "/api/v1/wake-word/evaluate",
        files={"audio": ("wake.wav", make_wav(), "audio/wav")},
    )
    assert response.status_code == 200, response.text
    user_id = client.get("/api/v1/auth/me").json()["id"]

    async def audit_details() -> list[dict[str, object]]:
        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(AuditLog.details_json).where(
                    AuditLog.user_id == user_id,
                    AuditLog.action == "wake_word.evaluated",
                )
            )
            return [json.loads(value) for (value,) in result.all()]

    details = asyncio.run(audit_details())
    assert len(details) == 1
    assert details[0]["status"] == "DISABLED"
    assert details[0]["detected"] is False
    assert "audio" not in details[0]
    assert "text" not in details[0]
