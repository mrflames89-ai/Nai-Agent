"""FastAPI dependencies and shared authentication helpers."""

from __future__ import annotations

from collections.abc import AsyncIterator
from datetime import datetime, timedelta, timezone

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .config import get_settings
from .database import get_db
from .models import User, UserSession
from .security import hash_token

settings = get_settings()

_UNAUTHORIZED = HTTPException(
    status_code=status.HTTP_401_UNAUTHORIZED,
    detail="Authentication required",
    headers={"WWW-Authenticate": "Bearer"},
)


def extract_token(request: Request) -> str | None:
    header = request.headers.get("authorization", "")
    if header.lower().startswith("bearer "):
        return header[7:].strip()
    return request.cookies.get(settings.session_cookie_name)


async def authenticate_token(token: str | None, db: AsyncSession) -> User:
    if not token:
        raise _UNAUTHORIZED
    result = await db.execute(
        select(UserSession).where(
            UserSession.token_hash == hash_token(token),
            UserSession.revoked_at.is_(None),
            UserSession.expires_at > datetime.now(timezone.utc),
        )
    )
    session = result.scalar_one_or_none()
    if session is None:
        raise _UNAUTHORIZED
    user = await db.get(User, session.user_id)
    if user is None or not user.is_active:
        raise _UNAUTHORIZED
    return user


async def get_current_user(
    request: Request, db: AsyncSession = Depends(get_db)
) -> AsyncIterator[User]:
    user = await authenticate_token(extract_token(request), db)
    yield user


def require_admin(user: User = Depends(get_current_user)) -> User:
    """Require an authenticated user with the admin role."""

    if user.role != "admin":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Admin role required")
    return user


async def get_ai_service(request: Request):
    return request.app.state.ai_service


def get_stt_service(request: Request):
    return request.app.state.stt_service


def get_wake_word_service(request: Request):
    return request.app.state.wake_word_service


def new_expiry() -> datetime:
    return datetime.now(timezone.utc) + timedelta(hours=settings.session_ttl_hours)
