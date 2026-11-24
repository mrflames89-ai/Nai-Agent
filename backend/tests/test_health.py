"""Health endpoint tests."""


def test_health_reports_database_and_configuration(client) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["checks"]["database"] == "ok"
    assert body["configuration"]["ai_provider"] == "mock"
    assert body["configuration"]["tts_provider"] == "none"
    assert response.headers.get("x-request-id")


def test_ai_health_reports_mock_provider(client) -> None:
    response = client.get("/api/v1/health/ai")
    assert response.status_code == 200
    body = response.json()
    assert body["provider"] == "mock"
    assert body["available"] is True
