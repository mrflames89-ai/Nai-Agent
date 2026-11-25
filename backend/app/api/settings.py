"""Authenticated user settings endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy.ext.asyncio import AsyncSession

from ..audit import record_audit
from ..database import get_db
from ..dependencies import get_current_user
from ..models import User
from ..schemas import UserSettingsRead, UserSettingsUpdate
from ..services.memory import ensure_settings, update_settings

router = APIRouter(prefix="/api/v1/settings", tags=["settings"])


@router.get("", response_model=UserSettingsRead)
async def read_settings(
    db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)
) -> UserSettingsRead:
    settings = await ensure_settings(db, user.id)
    await db.commit()
    return UserSettingsRead.model_validate(settings)


@router.patch("", response_model=UserSettingsRead)
async def patch_settings(
    payload: UserSettingsUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> UserSettingsRead:
    settings = await update_settings(db, user.id, payload)
    await record_audit(
        db,
        request,
        user_id=user.id,
        action="settings.updated",
        target_type="user_settings",
        target_id=user.id,
        details={"changed_fields": sorted(payload.model_fields_set)},
    )
    await db.commit()
    return UserSettingsRead.model_validate(settings)
