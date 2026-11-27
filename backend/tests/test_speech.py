"""Speech upload validation, authentication, and transcription endpoint tests."""

from __future__ import annotations

import asyncio
import io
import math
import struct
import uuid
import wave

from backend.app.api import speech as speech_api


def make_wav(seconds: float = 0.5, rate: int = 16_000, channels: int = 1) -> bytes:
    frames = int(seconds * rate)
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav:
        wav.setnchannels(channels)
        wav.setsampwidth(2)
        wav.setframerate(rate)
        samples = bytearray()
        for index in range(frames):
            value = int(3000 * math.sin(2 * math.pi * 440 * index / rate))
            samples.extend(struct.pack("<h", value))
        wav.writeframes(bytes(samples))
    return buffer.getvalue()


def register(client) -> None:
    email = f"speech-{uuid.uuid4().hex[:10]}@example.test"
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "a-long-test-password", "display_name": "Speaker"},
    )
    assert response.status_code == 201, response.text


def test_transcription_requires_authentication(client) -> None:
    response = client.post(
        "/api/v1/speech/transcribe",
        files={"audio": ("speech.wav", make_wav(), "audio/wav")},
    )
    assert response.status_code == 401


def test_transcription_with_mock_provider(client) -> None:
    register(client)
    response = client.post(
        "/api/v1/speech/transcribe",
        files={"audio": ("speech.wav", make_wav(), "audio/wav")},
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["provider"] == "mock"
    assert body["text"] == "NAI OFFLINE TRANSCRIPTION TEST"
    assert body["language"] == "en"
    assert body["audio_duration_seconds"] > 0
    assert body["real_time_factor"] is not None


def test_rejects_invalid_audio_types_and_content(client) -> None:
    register(client)
    assert client.post(
        "/api/v1/speech/transcribe",
        files={"audio": ("speech.mp3", make_wav(), "audio/mpeg")},
    ).status_code == 415
    assert client.post(
        "/api/v1/speech/transcribe",
        files={"audio": ("speech.wav", b"not a wav", "audio/wav")},
    ).status_code == 422
    assert client.post(
        "/api/v1/speech/transcribe",
        files={"audio": ("empty.wav", b"", "audio/wav")},
    ).status_code == 422
    truncated = make_wav()
    assert client.post(
        "/api/v1/speech/transcribe",
        files={"audio": ("truncated.wav", truncated[: len(truncated) // 2], "audio/wav")},
    ).status_code == 422


def test_rejects_audio_longer_than_configured_limit(client) -> None:
    register(client)
    # Default dev limit is 30s; 31s of 8kHz mono PCM stays below the byte cap.
    response = client.post(
        "/api/v1/speech/transcribe",
        files={"audio": ("long.wav", make_wav(31, rate=8_000), "audio/wav")},
    )
    assert response.status_code == 422
    assert "recording limit" in response.json()["detail"]


def test_stt_health_reports_mock_detail(client) -> None:
    response = client.get("/api/v1/health/stt")
    assert response.status_code == 200
    body = response.json()
    assert body["provider"] == "mock"
    assert body["available"] is True
    assert "not real speech recognition" in body["detail"]


def test_transcription_rate_limit_returns_429(client, monkeypatch) -> None:
    """The real in-process limiter rejects requests beyond its configured limit."""
    monkeypatch.setattr(speech_api._transcription_limiter, "limit", 1)
    register(client)
    assert client.post(
        "/api/v1/speech/transcribe",
        files={"audio": ("speech.wav", make_wav(), "audio/wav")},
    ).status_code == 200
    blocked = client.post(
        "/api/v1/speech/transcribe",
        files={"audio": ("speech.wav", make_wav(), "audio/wav")},
    )
    assert blocked.status_code == 429
    assert blocked.json()["detail"] == "Too many transcription requests"


def test_transcription_queue_timeout_returns_503(client, monkeypatch) -> None:
    """A deliberately busy queue exercises the bounded wait and its 503 mapping."""

    class BusySemaphore:
        async def acquire(self) -> bool:
            await asyncio.sleep(1.0)
            return True

        def release(self) -> None:
            pass

    monkeypatch.setattr(speech_api.settings, "stt_queue_timeout_seconds", 0.01)
    client.app.state.stt_semaphore = BusySemaphore()
    register(client)
    blocked = client.post(
        "/api/v1/speech/transcribe",
        files={"audio": ("speech.wav", make_wav(), "audio/wav")},
    )
    assert blocked.status_code == 503
    assert blocked.json()["detail"] == "Transcription queue is full"
