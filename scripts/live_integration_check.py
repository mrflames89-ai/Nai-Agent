"""End-to-end check of NAI against a live backend and Ollama instance.

    .\\.venv\\Scripts\\python.exe scripts/live_integration_check.py

Requires NAI_AI_PROVIDER=ollama on a running backend. Results are written to
reports/live_integration.json. The script never enables the mock provider.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
import websockets


def auth_headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def websocket_stream(api_base: str, token: str, message: str) -> dict[str, Any]:
    url = api_base.replace("http://", "ws://").replace("https://", "wss://")
    events: list[dict[str, Any]] = []
    async with websockets.connect(f"{url}/ws/chat?token={token}") as socket:
        await socket.send(json.dumps({"type": "message", "content": message}))
        while True:
            event = json.loads(await socket.recv())
            events.append(event)
            if event.get("type") in {"done", "error"}:
                break
    return {
        "event_count": len(events),
        "token_events": sum(1 for event in events if event.get("type") == "token"),
        "final_type": events[-1].get("type") if events else None,
        "final_content": events[-1].get("content") or events[-1].get("message") or "",
    }


def check(name: str, condition: bool, detail: str) -> dict[str, Any]:
    return {"check": name, "passed": bool(condition), "detail": detail}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--api-base", default="http://127.0.0.1:8000")
    parser.add_argument("--ollama-base", default="http://127.0.0.1:11434")
    parser.add_argument("--model", default="qwen3:4b")
    args = parser.parse_args()

    api = args.api_base.rstrip("/")
    ollama = args.ollama_base.rstrip("/")
    email = f"live-{uuid.uuid4().hex[:10]}@example.test"
    password = "live-integration-password"
    results: list[dict[str, Any]] = []

    with httpx.Client(timeout=httpx.Timeout(900, connect=5)) as client:
        ai_health = client.get(f"{api}/api/v1/health/ai")
        results.append(
            check(
                "health_ai_reports_ollama",
                ai_health.status_code == 200
                and ai_health.json().get("provider") == "ollama"
                and ai_health.json().get("available") is True,
                ai_health.text[:300],
            )
        )

        # Direct Ollama model-unavailable check (the backend never exposes Ollama).
        missing = client.post(
            f"{ollama}/api/chat",
            json={
                "model": "definitely-not-a-model:latest",
                "messages": [{"role": "user", "content": "Hi"}],
                "stream": False,
            },
        )
        results.append(
            check(
                "unavailable_model_reports_error",
                missing.status_code >= 400 or bool(missing.json().get("error")),
                f"HTTP {missing.status_code}: {missing.text[:200]}",
            )
        )

        registration = client.post(
            f"{api}/api/v1/auth/register",
            json={"email": email, "password": password, "display_name": "Live Tester"},
        )
        # Never write credentials (including token fragments) into the report.
        registration_detail = (
            f"HTTP {registration.status_code}; token_present="
            f"{'access_token' in registration.text}"
            if registration.status_code == 201
            else f"HTTP {registration.status_code}: {registration.text[:200]}"
        )
        results.append(check("registration", registration.status_code == 201, registration_detail))
        if registration.status_code != 201:
            _write_report(results, args.model)
            return 1
        token = registration.json()["access_token"]
        headers = auth_headers(token)

        basic = client.post(
            f"{api}/api/v1/chat",
            headers=headers,
            json={"message": "Reply with exactly: NAI LOCAL INFERENCE OK"},
        )
        basic_body = basic.json() if basic.status_code == 200 else {}
        results.append(
            check(
                "basic_question_uses_real_model",
                basic.status_code == 200
                and basic_body.get("provider") == "ollama"
                and "offline test provider" not in basic_body.get("content", "").lower()
                and bool(basic_body.get("content", "").strip()),
                f"HTTP {basic.status_code}: {str(basic_body.get('content'))[:200]}",
            )
        )
        conversation_id = basic_body.get("conversation_id")

        follow_up = client.post(
            f"{api}/api/v1/chat",
            headers=headers,
            json={
                "message": "My favourite colour is blue. Remember that.",
                "conversation_id": conversation_id,
            },
        )
        context_question = client.post(
            f"{api}/api/v1/chat",
            headers=headers,
            json={
                "message": "What is my favourite colour? Answer in one word.",
                "conversation_id": conversation_id,
            },
        )
        context_body = context_question.json() if context_question.status_code == 200 else {}
        results.append(
            check(
                "multi_turn_context",
                follow_up.status_code == 200
                and context_question.status_code == 200
                and conversation_id == context_body.get("conversation_id"),
                f"follow-up HTTP {follow_up.status_code}, context HTTP {context_question.status_code}",
            )
        )
        results.append(
            check(
                "context_answer_mentions_blue",
                "blue" in str(context_body.get("content", "")).lower(),
                str(context_body.get("content"))[:200],
            )
        )

        long_response = client.post(
            f"{api}/api/v1/chat",
            headers=headers,
            json={
                "message": "Write a 150-word explanation of modular software architecture.",
                "conversation_id": conversation_id,
            },
        )
        long_body = long_response.json() if long_response.status_code == 200 else {}
        results.append(
            check(
                "long_response",
                long_response.status_code == 200 and len(str(long_body.get("content", ""))) > 400,
                f"HTTP {long_response.status_code}, {len(str(long_body.get('content', '')))} chars",
            )
        )

        history = client.get(
            f"{api}/api/v1/conversations/{conversation_id}/messages", headers=headers
        )
        results.append(
            check(
                "conversation_history",
                history.status_code == 200 and len(history.json()) >= 8,
                f"HTTP {history.status_code}, {len(history.json()) if history.status_code == 200 else 0} messages",
            )
        )

        invalid = client.post(f"{api}/api/v1/chat", headers=headers, json={"message": "   "})
        results.append(check("invalid_empty_message", invalid.status_code == 422, f"HTTP {invalid.status_code}"))
        # Registration set a session cookie on this client; remove it so this
        # really is an anonymous request.
        client.cookies.clear()
        unauthorized = client.post(f"{api}/api/v1/chat", json={"message": "Hello"})
        results.append(check("unauthorized_rejected", unauthorized.status_code == 401, f"HTTP {unauthorized.status_code}"))
        unknown = client.post(
            f"{api}/api/v1/chat",
            headers=headers,
            json={"message": "Hello", "conversation_id": "doesnotexist"},
        )
        results.append(check("unknown_conversation", unknown.status_code == 404, f"HTTP {unknown.status_code}"))

    stream = asyncio.run(websocket_stream(api, token, "Stream a two-sentence greeting."))
    results.append(
        check(
            "websocket_streaming",
            stream["final_type"] == "done"
            and stream["token_events"] > 1
            and bool(stream["final_content"])
            and "offline test provider" not in stream["final_content"].lower(),
            json.dumps(stream)[:300],
        )
    )

    _write_report(results, args.model)
    failed = [item for item in results if not item["passed"]]
    print(json.dumps({"model": args.model, "results": results, "failed": len(failed)}, indent=2))
    return 1 if failed else 0


def _write_report(results: list[dict[str, Any]], model: str) -> None:
    output = Path("reports/live_integration.json")
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(
        json.dumps(
            {
                "generated_at": datetime.now(timezone.utc).isoformat(),
                "model": model,
                "results": results,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print(f"Report written to {output}")


if __name__ == "__main__":
    raise SystemExit(main())
