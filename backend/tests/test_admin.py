"""Phase 9 tests: role enforcement, admin bootstrap, and session control."""

from __future__ import annotations

import asyncio
import json
import uuid

from sqlalchemy import select

from backend.app.database import AsyncSessionLocal
from backend.app.models import AuditLog

PASSWORD = "a-long-admin-test-password"
ADMIN_EMAIL = "admin@example.test"


def _email(label: str) -> str:
    return f"{label}-{uuid.uuid4().hex[:10]}@example.test"


def _register(client, email: str, display_name: str = "Tester") -> dict:
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": PASSWORD, "display_name": display_name},
    )
    assert response.status_code == 201, response.text
    return response.json()


def _login(client, email: str) -> str:
    response = client.post(
        "/api/v1/auth/login", json={"email": email, "password": PASSWORD}
    )
    assert response.status_code == 200, response.text
    return response.json()["access_token"]


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_admin_bootstrap_and_role_enforcement(client) -> None:
    normal = _register(client, _email("member"))
    assert normal["role"] == "user"
    normal_token = _login(client, normal["email"])

    response = client.get("/api/v1/admin/users", headers=_auth(normal_token))
    assert response.status_code == 403

    client.cookies.clear()
    response = client.get("/api/v1/admin/users")
    assert response.status_code == 401

    admin = _register(client, ADMIN_EMAIL, "Bootstrap Admin")
    assert admin["role"] == "admin"
    admin_token = _login(client, ADMIN_EMAIL)

    response = client.get("/api/v1/admin/users", headers=_auth(admin_token))
    assert response.status_code == 200, response.text
    assert any(user["email"] == normal["email"] for user in response.json())

    response = client.patch(
        f"/api/v1/admin/users/{normal['id']}",
        json={"role": "admin"},
        headers=_auth(admin_token),
    )
    assert response.status_code == 200, response.text
    assert response.json()["role"] == "admin"

    response = client.patch(
        f"/api/v1/admin/users/{admin['id']}",
        json={"is_active": False},
        headers=_auth(admin_token),
    )
    assert response.status_code == 409

    promoted_token = _login(client, normal["email"])
    assert client.get("/api/v1/admin/users", headers=_auth(promoted_token)).status_code == 200


def test_admin_can_deactivate_user_without_auditing_email(client) -> None:
    member = _register(client, _email("deactivate"))
    admin_email = "admin-deactivate@example.test"
    admin = _register(client, admin_email, "Bootstrap Admin")
    admin_token = _login(client, admin_email)

    response = client.patch(
        f"/api/v1/admin/users/{member['id']}",
        json={"is_active": False},
        headers=_auth(admin_token),
    )
    assert response.status_code == 200, response.text
    assert response.json()["is_active"] is False

    client.cookies.clear()
    assert client.post(
        "/api/v1/auth/login",
        json={"email": member["email"], "password": PASSWORD},
    ).status_code == 401

    async def latest_admin_audit() -> AuditLog:
        async with AsyncSessionLocal() as db:
            result = await db.execute(
                select(AuditLog)
                .where(AuditLog.action == "admin.user_updated")
                .order_by(AuditLog.created_at.desc(), AuditLog.id.desc())
                .limit(1)
            )
            return result.scalar_one()

    entry = asyncio.run(latest_admin_audit())
    details = json.loads(entry.details_json)
    assert details == {"changed_fields": ["is_active"]}
    assert member["email"] not in entry.details_json


def test_session_listing_revocation_and_self_revoke_guard(client) -> None:
    member = _register(client, _email("sessions"))
    token_a = member["access_token"]
    token_b = _login(client, member["email"])

    client.cookies.clear()
    response = client.get("/api/v1/auth/sessions", headers=_auth(token_a))
    assert response.status_code == 200, response.text
    sessions = response.json()
    assert len(sessions) == 2
    current = [item for item in sessions if item["is_current"]]
    other = [item for item in sessions if not item["is_current"]]
    assert len(current) == 1 and len(other) == 1

    response = client.delete(
        f"/api/v1/auth/sessions/{current[0]['id']}", headers=_auth(token_a)
    )
    assert response.status_code == 409

    response = client.delete(
        f"/api/v1/auth/sessions/{other[0]['id']}", headers=_auth(token_a)
    )
    assert response.status_code == 204

    assert client.get("/api/v1/auth/me", headers=_auth(token_b)).status_code == 401
    assert client.get("/api/v1/auth/me", headers=_auth(token_a)).status_code == 200

    unknown = client.delete(
        "/api/v1/auth/sessions/does-not-exist", headers=_auth(token_a)
    )
    assert unknown.status_code == 404
