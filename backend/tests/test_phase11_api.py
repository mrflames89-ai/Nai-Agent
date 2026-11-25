"""Phase 11 API tests: language status, model controls, and honest metadata."""

from __future__ import annotations

import uuid

from backend.tests.test_speech import make_wav

PASSWORD = "a-long-phase11-test-password"


def _register(client, *, admin_email: str | None = None) -> dict:
    email = admin_email or f"phase11-{uuid.uuid4().hex[:10]}@example.test"
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": PASSWORD, "display_name": "Phase 11 Tester"},
    )
    assert response.status_code == 201, response.text
    login = client.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert login.status_code == 200, login.text
    return {"access_token": login.json()["access_token"], "email": email}


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_tts_health_reports_no_generator(client) -> None:
    response = client.get("/api/v1/health/tts")
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["provider"] == "none"
    assert body["available"] is False
    assert "non-generating" in body["detail"]


def test_language_catalogue_and_auto_fallback(client) -> None:
    token = _register(client)["access_token"]
    response = client.get("/api/v1/languages", headers=_auth(token))
    assert response.status_code == 200, response.text
    body = response.json()
    assert [item["code"] for item in body["languages"]] == ["en", "pcm", "yo", "ha", "ig"]
    assert all(item["lid_status"] == "BLOCKED" for item in body["languages"])
    assert body["asr_route"]["language"] == "en"
    assert "not verified" in " ".join(body["notes"])
    assert response.json()["default_llm_model"]

    response = client.get(
        "/api/v1/languages?configured_language=yo", headers=_auth(token)
    )
    assert response.status_code == 200, response.text
    assert response.json()["asr_route"]["language"] == "yo"

    assert client.get("/api/v1/languages?configured_language=de", headers=_auth(token)).status_code == 400
    client.cookies.clear()
    assert client.get("/api/v1/languages").status_code == 401


def test_model_status_is_read_only_for_users(client) -> None:
    token = _register(client)["access_token"]
    response = client.get("/api/v1/models", headers=_auth(token))
    assert response.status_code == 200, response.text
    body = response.json()
    assert any(item["id"] == "naijavox-2.0" for item in body)
    assert all("verification_status" in item for item in body)

    for method, path in (
        ("post", "/api/v1/models/naijavox-2.0/verify"),
        ("delete", "/api/v1/models/naijavox-2.0"),
        ("post", "/api/v1/models/naijavox-2.0/load"),
        ("post", "/api/v1/models/naijavox-2.0/unload"),
    ):
        assert getattr(client, method)(path, headers=_auth(token)).status_code == 403


def test_admin_model_controls_fail_closed(client) -> None:
    admin = _register(client, admin_email="phase11-admin@example.test")["access_token"]
    assert client.post(
        "/api/v1/models/naijavox-2.0/verify", headers=_auth(admin)
    ).status_code == 409
    assert client.post(
        "/api/v1/models/naijavox-2.0/load", headers=_auth(admin)
    ).status_code == 409
    removed = client.delete("/api/v1/models/naijavox-2.0", headers=_auth(admin))
    assert removed.status_code == 200, removed.text
    assert removed.json()["install_status"] == "REMOVED"
    assert client.post(
        "/api/v1/models/unknown/verify", headers=_auth(admin)
    ).status_code == 404


def test_transcription_exposes_language_route_metadata(client) -> None:
    token = _register(client)["access_token"]
    response = client.post(
        "/api/v1/speech/transcribe",
        files={"audio": ("speech.wav", make_wav(), "audio/wav")},
        data={"language": "yo"},
        headers=_auth(token),
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["language"] == "yo"
    assert body["language_source"] == "manual"
    assert body["language_verified"] is False
    assert body["detected_language"] is None
    assert body["normalisation"] == "none; diacritics preserved"
    assert body["provider"] == "mock"

    response = client.post(
        "/api/v1/speech/transcribe",
        files={"audio": ("speech.wav", make_wav(), "audio/wav")},
        data={"language": "auto"},
        headers=_auth(token),
    )
    assert response.status_code == 200, response.text
    body = response.json()
    assert body["language_source"] == "automatic-unavailable"
    assert body["language_verified"] is True
    assert body["fallback_reason"]

    response = client.post(
        "/api/v1/speech/transcribe",
        files={"audio": ("speech.wav", make_wav(), "audio/wav")},
        data={"language": "de"},
        headers=_auth(token),
    )
    assert response.status_code == 400
