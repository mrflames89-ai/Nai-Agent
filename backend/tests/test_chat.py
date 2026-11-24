"""Text chat, conversation history, and user isolation tests."""

import uuid


def _register(client, name: str = "Tester") -> str:
    email = f"{name}-{uuid.uuid4().hex[:10]}@example.test"
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "a-long-test-password", "display_name": name},
    )
    assert response.status_code == 201, response.text
    return email


def test_chat_persists_messages_and_supports_continuation(client) -> None:
    _register(client, "Alice")
    first = client.post("/api/v1/chat", json={"message": "Hello NAI"})
    assert first.status_code == 200, first.text
    body = first.json()
    assert body["provider"] == "mock"
    assert "offline test provider" in body["content"]
    conversation_id = body["conversation_id"]

    second = client.post(
        "/api/v1/chat",
        json={"message": "And another question", "conversation_id": conversation_id},
    )
    assert second.status_code == 200
    assert second.json()["conversation_id"] == conversation_id

    history = client.get(f"/api/v1/conversations/{conversation_id}/messages")
    assert history.status_code == 200
    messages = history.json()
    assert [item["role"] for item in messages] == ["user", "assistant", "user", "assistant"]
    assert messages[0]["content"] == "Hello NAI"


def test_user_cannot_access_another_users_conversation(client) -> None:
    _register(client, "Owner")
    created = client.post("/api/v1/chat", json={"message": "Private note"})
    conversation_id = created.json()["conversation_id"]
    assert client.get("/api/v1/conversations").json()

    client.post("/api/v1/auth/logout")
    _register(client, "Other")
    assert client.get("/api/v1/conversations").json() == []
    response = client.get(f"/api/v1/conversations/{conversation_id}/messages")
    assert response.status_code == 404
    assert client.post(
        "/api/v1/chat",
        json={"message": "Trying to continue", "conversation_id": conversation_id},
    ).status_code == 404


def test_chat_validation(client) -> None:
    _register(client)
    assert client.post("/api/v1/chat", json={"message": "   "}).status_code == 422
    assert client.get("/api/v1/chat").status_code == 405
