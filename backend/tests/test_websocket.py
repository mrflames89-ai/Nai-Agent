"""WebSocket streaming tests using the deterministic provider."""

import uuid


def test_websocket_streams_tokens_then_done(client) -> None:
    email = f"ws-{uuid.uuid4().hex[:10]}@example.test"
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "a-long-test-password", "display_name": "WS Tester"},
    )
    assert response.status_code == 201
    token = response.cookies["nai_session"]

    with client.websocket_connect(f"/ws/chat?token={token}") as socket:
        socket.send_json({"type": "message", "content": "Stream this answer"})
        events = []
        while True:
            event = socket.receive_json()
            events.append(event)
            if event["type"] in {"done", "error"}:
                break

    assert events[0]["type"] == "token"
    assert events[-1]["type"] == "done"
    assert "offline test provider" in events[-1]["content"]
    assert events[-1]["conversation_id"]


def test_websocket_rejects_missing_token(client) -> None:
    with client.websocket_connect("/ws/chat") as socket:
        socket.send_json({"type": "message", "content": "Hello"})
        assert socket.receive_json()["type"] == "error"
