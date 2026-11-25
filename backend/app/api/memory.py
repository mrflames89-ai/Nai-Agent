"""Authenticated per-user memory endpoints with retention controls."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from ..audit import record_audit
from ..database import get_db
from ..dependencies import get_current_user
from ..models import User
from ..schemas import (
    MemoryBulkResult,
    MemoryCreate,
    MemoryPurgeResult,
    MemoryRead,
    MemoryUpdate,
)
from ..services.memory import (
    clear_memories,
    create_memory,
    delete_memory,
    get_memory,
    list_memories,
    purge_expired,
    update_memory,
)

router = APIRouter(prefix="/api/v1/memories", tags=["memories"])


def _as_http_error(exc: Exception) -> HTTPException:
    if isinstance(exc, LookupError):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    if isinstance(exc, PermissionError):
        return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))
    if isinstance(exc, ValueError):
        return HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc))
    return HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Memory operation failed")


@router.get("", response_model=list[MemoryRead])
async def list_user_memories(
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[MemoryRead]:
    try:
        memories = await list_memories(db, user.id)
    except (LookupError, PermissionError, ValueError) as exc:
        raise _as_http_error(exc) from exc
    await record_audit(
        db,
        request,
        user_id=user.id,
        action="memory.listed",
        target_type="memory",
        details={"count": len(memories)},
    )
    await db.commit()
    return [MemoryRead.model_validate(item) for item in memories]


@router.post("", response_model=MemoryRead, status_code=status.HTTP_201_CREATED)
async def add_memory(
    payload: MemoryCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> MemoryRead:
    try:
        memory = await create_memory(db, user.id, payload)
    except (LookupError, PermissionError, ValueError) as exc:
        raise _as_http_error(exc) from exc
    await record_audit(
        db,
        request,
        user_id=user.id,
        action="memory.created",
        target_type="memory",
        target_id=memory.id,
        details={
            "memory_id": memory.id,
            "memory_type": memory.memory_type,
            "source_message_id": memory.source_message_id,
        },
    )
    await db.commit()
    return MemoryRead.model_validate(memory)


@router.post("/purge", response_model=MemoryPurgeResult)
async def purge_memories(
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> MemoryPurgeResult:
    try:
        deleted, retention_days = await purge_expired(db, user.id)
    except (LookupError, PermissionError, ValueError) as exc:
        raise _as_http_error(exc) from exc
    await record_audit(
        db,
        request,
        user_id=user.id,
        action="memory.purged",
        target_type="memory",
        details={"deleted": deleted, "retention_days": retention_days},
    )
    await db.commit()
    return MemoryPurgeResult(deleted=deleted, retention_days=retention_days)


@router.post("/clear", response_model=MemoryBulkResult)
async def clear_all_memories(
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> MemoryBulkResult:
    try:
        deleted = await clear_memories(db, user.id)
    except (LookupError, PermissionError, ValueError) as exc:
        raise _as_http_error(exc) from exc
    await record_audit(
        db,
        request,
        user_id=user.id,
        action="memory.cleared",
        target_type="memory",
        details={"deleted": deleted},
    )
    await db.commit()
    return MemoryBulkResult(deleted=deleted)


@router.get("/{memory_id}", response_model=MemoryRead)
async def read_memory(
    memory_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> MemoryRead:
    try:
        memory = await get_memory(db, user.id, memory_id)
    except (LookupError, PermissionError, ValueError) as exc:
        raise _as_http_error(exc) from exc
    return MemoryRead.model_validate(memory)


@router.patch("/{memory_id}", response_model=MemoryRead)
async def patch_memory(
    memory_id: str,
    payload: MemoryUpdate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> MemoryRead:
    try:
        memory = await update_memory(db, user.id, memory_id, payload)
    except (LookupError, PermissionError, ValueError) as exc:
        raise _as_http_error(exc) from exc
    await record_audit(
        db,
        request,
        user_id=user.id,
        action="memory.updated",
        target_type="memory",
        target_id=memory.id,
        details={
            "memory_id": memory.id,
            "memory_type": memory.memory_type,
            "changed_fields": sorted(payload.model_fields_set),
        },
    )
    await db.commit()
    return MemoryRead.model_validate(memory)


@router.delete("/{memory_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_memory(
    memory_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Response:
    try:
        memory = await delete_memory(db, user.id, memory_id)
    except (LookupError, PermissionError, ValueError) as exc:
        raise _as_http_error(exc) from exc
    await record_audit(
        db,
        request,
        user_id=user.id,
        action="memory.deleted",
        target_type="memory",
        target_id=memory.id,
        details={"memory_id": memory.id, "memory_type": memory.memory_type},
    )
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
