"""Phase 8 tests: allow-listed tasks, confirmation, isolation, and audits."""

from __future__ import annotations

import asyncio
import json
import uuid

from sqlalchemy import select, update

from backend.app.database import AsyncSessionLocal
from backend.app.models import AuditLog, Memory, Reminder, TaskRecord

PASSWORD = "a-long-task-test-password"


def _email(label: str) -> str:
    return f"{label}-{uuid.uuid4().hex[:10]}@example.test"


def _register(client, label: str) -> str:
    email = _email(label)
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": PASSWORD, "display_name": label},
    )
    assert response.status_code == 201, response.text
    return email


def _login(client, email: str) -> None:
    response = client.post(
        "/api/v1/auth/login", json={"email": email, "password": PASSWORD}
    )
    assert response.status_code == 200, response.text


def _user_id(client) -> str:
    return client.get("/api/v1/auth/me").json()["id"]


def _audit_details(user_id: str) -> list[dict]:
    async def run() -> list[dict]:
        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(AuditLog.details_json).where(AuditLog.user_id == user_id)
            )
            return [json.loads(value) for (value,) in result.all()]

    return asyncio.run(run())


def _task_status(task_id: str) -> str:
    async def run() -> str:
        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(TaskRecord.status).where(TaskRecord.id == task_id)
            )
            return result.scalar_one()

    return asyncio.run(run())


def test_tool_catalog_is_allow_listed_and_endpoints_require_auth(client) -> None:
    anonymous_tools = client.get("/api/v1/tasks/tools")
    assert anonymous_tools.status_code == 401

    _register(client, "TaskCatalog")
    response = client.get("/api/v1/tasks/tools")
    assert response.status_code == 200, response.text
    tools = {item["name"]: item for item in response.json()["tools"]}
    assert set(tools) == {
        "clock",
        "calculate",
        "conversation.summary",
        "reminder.create",
        "note.create",
    }
    assert tools["reminder.create"]["requires_confirmation"] is True
    assert tools["note.create"]["requires_confirmation"] is True
    assert tools["calculate"]["requires_confirmation"] is False
    assert "shell" not in tools

    client.post("/api/v1/auth/logout")
    assert client.get("/api/v1/tasks").status_code == 401
    assert client.get("/api/v1/tasks/tools").status_code == 401
    assert client.post(
        "/api/v1/tasks", json={"tool": "clock", "arguments": {}}
    ).status_code == 401


def test_read_only_tools_execute_immediately(client) -> None:
    _register(client, "ReadOnlyTasks")
    calculation = client.post(
        "/api/v1/tasks",
        json={"tool": "calculate", "arguments": {"expression": "2 + 3 * (4 - 1)"}},
    )
    assert calculation.status_code == 201, calculation.text
    payload = calculation.json()
    assert payload["status"] == "completed"
    assert payload["requires_confirmation"] is False
    assert payload["result"]["value"] == 11

    clock = client.post("/api/v1/tasks", json={"tool": "clock", "arguments": {}})
    assert clock.status_code == 201, clock.text
    assert clock.json()["status"] == "completed"
    assert clock.json()["result"]["utc"].endswith("Z")

    summary = client.post(
        "/api/v1/tasks",
        json={"tool": "conversation.summary", "arguments": {"limit": 3}},
    )
    assert summary.status_code == 201, summary.text
    assert summary.json()["result"]["message_count"] == 0

    listing = client.get("/api/v1/tasks")
    assert listing.status_code == 200
    assert len(listing.json()) == 3
    assert all("payload" not in item and "arguments" not in item for item in listing.json())


def test_reminder_confirmation_is_explicit_and_single_use(client) -> None:
    _register(client, "ReminderOwner")
    secret = "Call the secure lab line"
    created = client.post(
        "/api/v1/tasks",
        json={
            "tool": "reminder.create",
            "arguments": {"content": secret, "due_at": "2030-01-01T09:00:00+01:00"},
        },
    )
    assert created.status_code == 201, created.text
    task = created.json()
    assert task["status"] == "awaiting_confirmation"
    assert task["requires_confirmation"] is True
    assert task["result"] is None

    assert client.post(
        f"/api/v1/tasks/{task['id']}/confirm", json={}
    ).status_code == 422
    confirmed = client.post(
        f"/api/v1/tasks/{task['id']}/confirm", json={"confirm": True}
    )
    assert confirmed.status_code == 200, confirmed.text
    assert confirmed.json()["status"] == "completed"
    assert confirmed.json()["result"]["created"] is True
    assert client.post(
        f"/api/v1/tasks/{task['id']}/confirm", json={"confirm": True}
    ).status_code == 409

    user_id = _user_id(client)

    async def reminder_count() -> int:
        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(Reminder).where(Reminder.user_id == user_id)
            )
            reminders = result.scalars().all()
            assert len(reminders) == 1
            assert reminders[0].content == secret
            assert reminders[0].due_at is not None
            return len(reminders)

    assert asyncio.run(reminder_count()) == 1
    combined = json.dumps(_audit_details(user_id))
    assert secret not in combined
    assert all("content" not in item and "due_at" not in item for item in _audit_details(user_id))
    assert _task_status(task["id"]) == "completed"


def test_pending_task_cap_is_enforced(client) -> None:
    """The DB-backed pending bound rejects the next staged side effect with 403."""
    from backend.app.config import get_settings

    _register(client, "PendingCap")
    limit = get_settings().task_max_pending
    for index in range(limit):
        created = client.post(
            "/api/v1/tasks",
            json={
                "tool": "reminder.create",
                "arguments": {"content": f"Pending test {index}"},
            },
        )
        assert created.status_code == 201, created.text
        assert created.json()["status"] == "awaiting_confirmation"
    blocked = client.post(
        "/api/v1/tasks",
        json={"tool": "reminder.create", "arguments": {"content": "One too many"}},
    )
    assert blocked.status_code == 403, blocked.text
    assert blocked.json()["detail"] == "Too many tasks awaiting confirmation"
    assert len(client.get("/api/v1/tasks").json()) == limit


def test_task_isolation_and_cancel(client) -> None:
    owner_email = _register(client, "TaskOwner")
    created = client.post(
        "/api/v1/tasks",
        json={"tool": "reminder.create", "arguments": {"content": "Private reminder"}},
    )
    assert created.status_code == 201
    task_id = created.json()["id"]

    _register(client, "TaskOther")
    assert client.get("/api/v1/tasks").json() == []
    assert client.post(
        f"/api/v1/tasks/{task_id}/confirm", json={"confirm": True}
    ).status_code == 404
    assert client.delete(f"/api/v1/tasks/{task_id}").status_code == 404

    _login(client, owner_email)
    cancelled = client.delete(f"/api/v1/tasks/{task_id}")
    assert cancelled.status_code == 204, cancelled.text
    assert _task_status(task_id) == "cancelled"
    assert client.post(
        f"/api/v1/tasks/{task_id}/confirm", json={"confirm": True}
    ).status_code == 409


def test_note_task_respects_memory_enabled(client) -> None:
    _register(client, "NoteTaskOwner")
    disabled = client.patch("/api/v1/settings", json={"memory_enabled": False})
    assert disabled.status_code == 200
    blocked = client.post(
        "/api/v1/tasks",
        json={"tool": "note.create", "arguments": {"content": "Should be blocked"}},
    )
    assert blocked.status_code == 403

    enabled = client.patch("/api/v1/settings", json={"memory_enabled": True})
    assert enabled.status_code == 200
    created = client.post(
        "/api/v1/tasks",
        json={
            "tool": "note.create",
            "arguments": {"content": "Prefers concise replies", "memory_type": "preference"},
        },
    )
    assert created.status_code == 201
    confirmed = client.post(
        f"/api/v1/tasks/{created.json()['id']}/confirm", json={"confirm": True}
    )
    assert confirmed.status_code == 200, confirmed.text

    user_id = _user_id(client)

    async def memories() -> list[Memory]:
        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(Memory).where(Memory.user_id == user_id)
            )
            return list(result.scalars().all())

    items = asyncio.run(memories())
    assert len(items) == 1
    assert items[0].memory_type == "preference"


def test_invalid_tools_fail_closed_and_failed_task_is_recorded(client) -> None:
    _register(client, "InvalidTaskOwner")
    assert client.post(
        "/api/v1/tasks", json={"tool": "shell", "arguments": {"command": "whoami"}}
    ).status_code == 422
    assert client.post(
        "/api/v1/tasks",
        json={"tool": "calculate", "arguments": {"expression": "2+2", "extra": 1}},
    ).status_code == 422
    assert client.post(
        "/api/v1/tasks",
        json={"tool": "calculate", "arguments": {"expression": "__import__('os')"}},
    ).status_code == 422

    pending = client.post(
        "/api/v1/tasks",
        json={"tool": "reminder.create", "arguments": {"content": "Will fail"}},
    )
    assert pending.status_code == 201
    task_id = pending.json()["id"]

    async def corrupt() -> None:
        async with AsyncSessionLocal() as db:
            await db.execute(
                update(TaskRecord)
                .where(TaskRecord.id == task_id)
                .values(payload_json=json.dumps({"type": "run_shell", "command": "whoami"}))
            )
            await db.commit()

    asyncio.run(corrupt())
    failed = client.post(
        f"/api/v1/tasks/{task_id}/confirm", json={"confirm": True}
    )
    assert failed.status_code == 422, failed.text
    assert _task_status(task_id) == "failed"
    assert client.post(
        f"/api/v1/tasks/{task_id}/confirm", json={"confirm": True}
    ).status_code == 409
