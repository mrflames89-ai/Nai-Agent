"""Registration, login, logout, and current-user endpoints."""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import get_settings
from ..database import get_db
from ..dependencies import get_current_user, new_expiry
from ..models import AuditLog, User, UserSession, new_id, utcnow
from ..schemas import AuthResponse, LoginRequest, RegisterRequest, UserPublic
from ..security import (
    InMemoryRateLimiter,
    hash_password,
    hash_token,
    new_session_token,
    verify_password,
)

router = APIRouter(prefix="/api/v1/auth", tags=["auth"])
settings = get_settings()
_limiter = InMemoryRateLimiter(settings.auth_rate_limit, settings.auth_rate_window_seconds)


def _client_key(request: Request, email: str) -> str:
    return f"{request.client.host if request.client else 'unknown'}:{email.lower()}"


async def _audit(
    db: AsyncSession,
    *,
    user_id: str | None,
    action: str,
    request: Request,
    correlation_id: str | None,
) -> None:
    db.add(
        AuditLog(
            id=new_id(),
            user_id=user_id,
            action=action,
            target_type="user",
            target_id=user_id,
            correlation_id=correlation_id,
            details_json=json.dumps({"path": request.url.path}),
            ip_address=request.client.host if request.client else None,
        )
    )


def _set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        key=settings.session_cookie_name,
        value=token,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        max_age=settings.session_ttl_hours * 3600,
        path="/",
    )


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
async def register(
    payload: RegisterRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> AuthResponse:
    if not _limiter.allow(_client_key(request, payload.email)):
        raise HTTPException(status_code=429, detail="Too many authentication attempts")

    existing = await db.execute(select(User.id).where(User.email == payload.email))
    if existing.scalar_one_or_none() is not None:
        raise HTTPException(status_code=409, detail="An account with that email exists")

    user = User(
        id=new_id(),
        email=payload.email,
        display_name=payload.display_name,
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    await _audit(db, user_id=user.id, action="user.registered", request=request,
                 correlation_id=getattr(request.state, "correlation_id", None))
    await db.commit()

    token = new_session_token()
    db.add(
        UserSession(
            id=new_id(),
            user_id=user.id,
            token_hash=hash_token(token),
            created_at=utcnow(),
            expires_at=new_expiry(),
            ip_address=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent", "")[:300],
        )
    )
    await db.commit()
    _set_session_cookie(response, token)
    return AuthResponse(**UserPublic.model_validate(user).model_dump(), access_token=token)


@router.post("/login", response_model=AuthResponse)
async def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
) -> AuthResponse:
    if not _limiter.allow(_client_key(request, payload.email)):
        raise HTTPException(status_code=429, detail="Too many authentication attempts")

    result = await db.execute(select(User).where(User.email == payload.email))
    user = result.scalar_one_or_none()
    if user is None or not user.is_active or not verify_password(payload.password, user.password_hash):
        await _audit(db, user_id=user.id if user else None, action="auth.login_failed",
                     request=request, correlation_id=getattr(request.state, "correlation_id", None))
        await db.commit()
        raise HTTPException(status_code=401, detail="Invalid email or password")

    token = new_session_token()
    db.add(
        UserSession(
            id=new_id(),
            user_id=user.id,
            token_hash=hash_token(token),
            created_at=utcnow(),
            expires_at=new_expiry(),
            ip_address=request.client.host if request.client else None,
            user_agent=request.headers.get("user-agent", "")[:300],
        )
    )
    await _audit(db, user_id=user.id, action="auth.login", request=request,
                 correlation_id=getattr(request.state, "correlation_id", None))
    await db.commit()
    _set_session_cookie(response, token)
    return AuthResponse(**UserPublic.model_validate(user).model_dump(), access_token=token)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Response:
    token = request.cookies.get(settings.session_cookie_name)
    if not token:
        header = request.headers.get("authorization", "")
        token = header[7:].strip() if header.lower().startswith("bearer ") else None
    if token:
        result = await db.execute(
            select(UserSession).where(
                UserSession.token_hash == hash_token(token), UserSession.user_id == user.id
            )
        )
        session = result.scalar_one_or_none()
        if session is not None:
            session.revoked_at = utcnow()
    await _audit(db, user_id=user.id, action="auth.logout", request=request,
                 correlation_id=getattr(request.state, "correlation_id", None))
    await db.commit()
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    response.delete_cookie(settings.session_cookie_name, path="/")
    return response


@router.get("/me", response_model=UserPublic)
async def me(user: User = Depends(get_current_user)) -> UserPublic:
    return UserPublic.model_validate(user)
