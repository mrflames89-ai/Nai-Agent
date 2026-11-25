"""Authentication and isolation tests."""

import uuid

from backend.app.database import AsyncSessionLocal
from backend.app.models import User


def _email() -> str:
    return f"user-{uuid.uuid4().hex[:10]}@example.test"


def test_register_login_logout(client) -> None:
    email = _email()
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "a-long-test-password", "display_name": "Tester"},
    )
    assert response.status_code == 201
    user = response.json()
    assert user["email"] == email
    assert "password" not in user

    assert client.get("/api/v1/auth/me").status_code == 200

    assert client.post("/api/v1/auth/logout").status_code == 204
    assert client.get("/api/v1/auth/me").status_code == 401

    assert client.post(
        "/api/v1/auth/login", json={"email": email, "password": "wrong-password"}
    ).status_code == 401
    assert client.post(
        "/api/v1/auth/login", json={"email": email, "password": "a-long-test-password"}
    ).status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 200


def test_password_is_hashed_at_rest(client) -> None:
    import asyncio

    from sqlalchemy import select

    email = _email()
    password = "another-long-test-password"
    client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": password, "display_name": "Tester"},
    )

    async def stored_hash() -> str:
        async with AsyncSessionLocal() as db:
            result = await db.execute(select(User).where(User.email == email))
            return result.scalar_one().password_hash

    value = asyncio.run(stored_hash())
    assert value != password
    assert password not in value


def test_validation_rejects_weak_password(client) -> None:
    response = client.post(
        "/api/v1/auth/register",
        json={"email": _email(), "password": "short", "display_name": "Tester"},
    )
    assert response.status_code == 422


def test_authorization_header_takes_precedence_over_cookie(client) -> None:
    first_email = _email()
    first = client.post(
        "/api/v1/auth/register",
        json={"email": first_email, "password": "a-long-test-password", "display_name": "First"},
    )
    assert first.status_code == 201
    first_token = first.json()["access_token"]

    second_email = _email()
    second = client.post(
        "/api/v1/auth/register",
        json={"email": second_email, "password": "a-long-test-password", "display_name": "Second"},
    )
    assert second.status_code == 201

    assert client.get("/api/v1/auth/me").json()["email"] == second_email
    explicit = client.get(
        "/api/v1/auth/me", headers={"Authorization": f"Bearer {first_token}"}
    )
    assert explicit.status_code == 200
    assert explicit.json()["email"] == first_email
