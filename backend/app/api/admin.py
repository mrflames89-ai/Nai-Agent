"""Role-restricted user administration endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..audit import record_audit
from ..database import get_db
from ..dependencies import require_admin
from ..models import User
from ..schemas import AdminUserRead, AdminUserUpdate

router = APIRouter(prefix="/api/v1/admin", tags=["admin"])


@router.get("/users", response_model=list[AdminUserRead])
async def list_users(
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
) -> list[AdminUserRead]:
    result = await db.execute(select(User).order_by(User.created_at.desc(), User.id.desc()))
    return [AdminUserRead.model_validate(user) for user in result.scalars().all()]


@router.patch("/users/{user_id}", response_model=AdminUserRead)
async def update_user(
    user_id: str,
    payload: AdminUserUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
) -> AdminUserRead:
    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if user.id == admin.id:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Administrators cannot modify their own account here",
        )

    changed_fields: list[str] = []
    if payload.role is not None and payload.role != user.role:
        user.role = payload.role
        changed_fields.append("role")
    if payload.is_active is not None and payload.is_active != user.is_active:
        user.is_active = payload.is_active
        changed_fields.append("is_active")

    await record_audit(
        db,
        request,
        user_id=admin.id,
        action="admin.user_updated",
        target_type="user",
        target_id=user.id,
        details={"changed_fields": changed_fields},
    )
    await db.commit()
    return AdminUserRead.model_validate(user)
