"""Phase 7 tests: per-user memory, settings, permissions, retention, and audits."""

from __future__ import annotations

import asyncio
import json
import uuid
from datetime import timedelta

from sqlalchemy import select, update

from backend.app.database import AsyncSessionLocal
from backend.app.models import AuditLog, Memory, UserSettings, utcnow
from backend.app.services.memory import ensure_settings

PASSWORD = "a-long-memory-test-password"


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


def _age_memory(memory_id: str, days: int) -> None:
    async def run() -> None:
        async with AsyncSessionLocal() as db:
            await db.execute(
                update(Memory)
                .where(Memory.id == memory_id)
                .values(created_at=utcnow() - timedelta(days=days))
            )
            await db.commit()

    asyncio.run(run())


def test_settings_defaults_are_private_and_writes_are_validated(client) -> None:
    owner_email = _register(client, "SettingsOwner")
    response = client.get("/api/v1/settings")
    assert response.status_code == 200, response.text
    settings = response.json()
    assert settings["theme"] == "system"
    assert settings["memory_enabled"] is True
    assert settings["microphone_enabled"] is False
    assert settings["audio_storage_enabled"] is False
    assert settings["retention_days"] == 30

    updated = client.patch(
        "/api/v1/settings",
        json={"theme": "dark", "memory_enabled": True, "retention_days": 7},
    )
    assert updated.status_code == 200, updated.text
    assert updated.json()["theme"] == "dark"
    assert updated.json()["retention_days"] == 7

    # Raw-audio storage is read-only and extra fields are rejected explicitly.
    assert client.patch(
        "/api/v1/settings", json={"audio_storage_enabled": True}
    ).status_code == 422
    for payload in (
        {"retention_days": 0},
        {"retention_days": 3651},
        {"theme": "solarized"},
        {"memory_enabled": "maybe"},
        {},
    ):
        assert client.patch("/api/v1/settings", json=payload).status_code == 422

    _register(client, "SettingsOther")
    other = client.get("/api/v1/settings").json()
    assert other["theme"] == "system"
    assert other["retention_days"] == 30

    _login(client, owner_email)
    assert client.get("/api/v1/settings").json()["theme"] == "dark"


def test_settings_first_use_creation_is_concurrent_safe(client) -> None:
    _register(client, "ConcurrentSettings")
    user_id = client.get("/api/v1/auth/me").json()["id"]

    async def load_settings() -> int:
        async with AsyncSessionLocal() as db:
            settings = await ensure_settings(db, user_id)
            await db.commit()
            return settings.retention_days

    async def count_settings() -> int:
        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(UserSettings).where(UserSettings.user_id == user_id)
            )
            return len(result.scalars().all())

    async def run_concurrently() -> list[int]:
        return await asyncio.gather(*(load_settings() for _ in range(6)))

    assert asyncio.run(run_concurrently()) == [30] * 6
    assert asyncio.run(count_settings()) == 1
    assert client.get("/api/v1/settings").json()["retention_days"] == 30


def test_memory_crud_and_source_message_ownership(client) -> None:
    owner_email = _register(client, "MemoryOwner")
    created = client.post(
        "/api/v1/memories",
        json={"content": "  The project code is NAI-7.  ", "memory_type": " NOTE "},
    )
    assert created.status_code == 201, created.text
    first = created.json()
    assert first["content"] == "The project code is NAI-7."
    assert first["memory_type"] == "note"
    assert first["source_message_id"] is None

    chat = client.post("/api/v1/chat", json={"message": "My favourite colour is blue"})
    assert chat.status_code == 200, chat.text
    conversation_id = chat.json()["conversation_id"]
    history = client.get(f"/api/v1/conversations/{conversation_id}/messages")
    assert history.status_code == 200
    source_message_id = history.json()[0]["id"]

    linked = client.post(
        "/api/v1/memories",
        json={
            "content": "Prefers blue",
            "memory_type": "preference",
            "source_message_id": source_message_id,
        },
    )
    assert linked.status_code == 201, linked.text
    second = linked.json()
    assert second["source_message_id"] == source_message_id

    patched = client.patch(
        f"/api/v1/memories/{first['id']}",
        json={"content": "The project code is NAI-7 (updated)", "memory_type": "fact"},
    )
    assert patched.status_code == 200, patched.text
    assert patched.json()["content"] == "The project code is NAI-7 (updated)"
    assert patched.json()["memory_type"] == "fact"

    cleared_source = client.patch(
        f"/api/v1/memories/{second['id']}", json={"source_message_id": None}
    )
    assert cleared_source.status_code == 200
    assert cleared_source.json()["source_message_id"] is None

    listed = client.get("/api/v1/memories")
    assert listed.status_code == 200
    assert {item["id"] for item in listed.json()} == {first["id"], second["id"]}
    single = client.get(f"/api/v1/memories/{first['id']}")
    assert single.status_code == 200
    assert single.json()["content"] == "The project code is NAI-7 (updated)"

    _register(client, "MemoryOther")
    assert client.get("/api/v1/memories").json() == []
    assert client.get(f"/api/v1/memories/{first['id']}").status_code == 404
    assert client.patch(
        f"/api/v1/memories/{first['id']}", json={"content": "intrusion"}
    ).status_code == 404
    assert client.delete(f"/api/v1/memories/{first['id']}").status_code == 404

    foreign_source = client.post(
        "/api/v1/memories",
        json={"content": "Stolen source", "source_message_id": source_message_id},
    )
    assert foreign_source.status_code == 404

    own = client.post("/api/v1/memories", json={"content": "Other user's own note"})
    assert own.status_code == 201
    foreign_source_update = client.patch(
        f"/api/v1/memories/{own.json()['id']}",
        json={"source_message_id": source_message_id},
    )
    assert foreign_source_update.status_code == 404

    _login(client, owner_email)
    assert len(client.get("/api/v1/memories").json()) == 2


def test_disabled_memory_blocks_writes_but_allows_deletion(client) -> None:
    _register(client, "DisabledMemory")
    created = client.post("/api/v1/memories", json={"content": "Temporary note"})
    assert created.status_code == 201
    memory_id = created.json()["id"]

    disabled = client.patch("/api/v1/settings", json={"memory_enabled": False})
    assert disabled.status_code == 200
    assert client.post(
        "/api/v1/memories", json={"content": "Should be rejected"}
    ).status_code == 403
    assert client.patch(
        f"/api/v1/memories/{memory_id}", json={"content": "Should be rejected"}
    ).status_code == 403

    # Reading and removing stored data remain available while writes are off.
    assert len(client.get("/api/v1/memories").json()) == 1
    assert client.delete(f"/api/v1/memories/{memory_id}").status_code == 204
    assert client.get("/api/v1/memories").json() == []

    enabled = client.patch("/api/v1/settings", json={"memory_enabled": True})
    assert enabled.status_code == 200
    assert client.post(
        "/api/v1/memories", json={"content": "Allowed again"}
    ).status_code == 201


def test_invalid_memory_requests(client) -> None:
    _register(client, "InvalidMemory")
    assert client.post(
        "/api/v1/memories", json={"content": "Nope", "memory_type": "unknown"}
    ).status_code == 422
    assert client.post(
        "/api/v1/memories", json={"content": "   "}
    ).status_code == 422
    assert client.post(
        "/api/v1/memories", json={"content": "Nope", "extra": "field"}
    ).status_code == 422
    assert client.post(
        "/api/v1/memories",
        json={"content": "Nope", "source_message_id": "does-not-exist"},
    ).status_code == 404

    created = client.post("/api/v1/memories", json={"content": "Keep me"})
    assert created.status_code == 201
    memory_id = created.json()["id"]
    for payload in ({}, {"content": None}, {"memory_type": None}, {"extra": 1}):
        assert client.patch(
            f"/api/v1/memories/{memory_id}", json=payload
        ).status_code == 422
    assert client.get(f"/api/v1/memories/{uuid.uuid4().hex}").status_code == 404


def test_retention_hides_expires_then_purge_and_clear(client) -> None:
    _register(client, "RetentionOwner")
    old = client.post("/api/v1/memories", json={"content": "Old note"})
    fresh = client.post("/api/v1/memories", json={"content": "Fresh note"})
    assert old.status_code == 201 and fresh.status_code == 201
    _age_memory(old.json()["id"], days=40)

    listed = client.get("/api/v1/memories").json()
    assert [item["content"] for item in listed] == ["Fresh note"]
    assert client.get(f"/api/v1/memories/{old.json()['id']}").status_code == 404

    purge = client.post("/api/v1/memories/purge")
    assert purge.status_code == 200, purge.text
    assert purge.json() == {"deleted": 1, "retention_days": 30}
    assert client.post("/api/v1/memories/purge").json()["deleted"] == 0

    clear = client.post("/api/v1/memories/clear")
    assert clear.status_code == 200
    assert clear.json() == {"deleted": 1}
    assert client.get("/api/v1/memories").json() == []

    # Shortening retention hides data immediately; purge removes it explicitly.
    recent = client.post("/api/v1/memories", json={"content": "Seven-day note"})
    assert recent.status_code == 201
    _age_memory(recent.json()["id"], days=10)
    assert client.patch(
        "/api/v1/settings", json={"retention_days": 7}
    ).status_code == 200
    assert client.get("/api/v1/memories").json() == []
    assert client.post("/api/v1/memories/purge").json()["deleted"] == 1


def test_memory_endpoints_require_authentication(client) -> None:
    for response in (
        client.get("/api/v1/settings"),
        client.patch("/api/v1/settings", json={"theme": "dark"}),
        client.get("/api/v1/memories"),
        client.post("/api/v1/memories", json={"content": "Anonymous"}),
        client.post("/api/v1/memories/purge"),
        client.post("/api/v1/memories/clear"),
        client.get(f"/api/v1/memories/{uuid.uuid4().hex}"),
        client.patch(
            f"/api/v1/memories/{uuid.uuid4().hex}", json={"content": "Anonymous"}
        ),
        client.delete(f"/api/v1/memories/{uuid.uuid4().hex}"),
    ):
        assert response.status_code == 401, response.text


def test_audit_records_never_contain_memory_content(client) -> None:
    client.post(
        "/api/v1/auth/register",
        json={
            "email": _email("AuditOwner"),
            "password": PASSWORD,
            "display_name": "AuditOwner",
        },
    )
    secret_one = "TOP-SECRET-MEMORY-CONTENT-8f31a"
    secret_two = "ANOTHER-SECRET-MEMORY-CONTENT-62bd"
    created = client.post(
        "/api/v1/memories", json={"content": secret_one, "memory_type": "note"}
    )
    assert created.status_code == 201
    memory_id = created.json()["id"]
    assert client.patch(
        f"/api/v1/memories/{memory_id}", json={"content": secret_two}
    ).status_code == 200
    assert client.patch(
        "/api/v1/settings", json={"retention_days": 14, "theme": "light"}
    ).status_code == 200
    assert client.delete(f"/api/v1/memories/{memory_id}").status_code == 204
    user_id = client.get("/api/v1/auth/me").json()["id"]

    async def audit_details() -> list[dict[str, object]]:
        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(AuditLog.details_json).where(AuditLog.user_id == user_id)
            )
            return [json.loads(value) for (value,) in result.all()]

    details = asyncio.run(audit_details())
    combined = json.dumps(details)
    assert secret_one not in combined
    assert secret_two not in combined
    assert all("content" not in item and "text" not in item for item in details)

    async def audit_actions() -> set[str]:
        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(AuditLog.action).where(AuditLog.user_id == user_id)
            )
            return set(result.scalars().all())

    actions = asyncio.run(audit_actions())
    assert {"memory.created", "memory.updated", "settings.updated", "memory.deleted"} <= actions
    changed_field_sets = {
        tuple(item["changed_fields"])
        for item in details
        if "changed_fields" in item
    }
    assert ("content",) in changed_field_sets
    assert ("retention_days", "theme") in changed_field_sets
