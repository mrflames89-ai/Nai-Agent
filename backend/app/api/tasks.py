"""Authenticated allow-listed task endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from ..audit import record_audit
from ..database import get_db
from ..dependencies import get_current_user
from ..models import User
from ..schemas import TaskConfirm, TaskCreate, TaskRead, ToolCatalogRead
from ..services.task import (
    TaskConflictError,
    ToolInputError,
    available_tools,
    cancel_task,
    confirm_task,
    create_task,
    list_tasks,
)

router = APIRouter(prefix="/api/v1/tasks", tags=["tasks"])


def _as_http_error(exc: Exception) -> HTTPException:
    if isinstance(exc, (ToolInputError, ValueError)):
        return HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail=str(exc)
        )
    if isinstance(exc, LookupError):
        return HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc))
    if isinstance(exc, PermissionError):
        return HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail=str(exc))
    if isinstance(exc, TaskConflictError):
        return HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc))
    return HTTPException(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Task operation failed"
    )


@router.get("/tools", response_model=ToolCatalogRead)
async def read_tool_catalog(
    user: User = Depends(get_current_user),
) -> ToolCatalogRead:
    return ToolCatalogRead(tools=available_tools())


@router.get("", response_model=list[TaskRead])
async def read_tasks(
    db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)
) -> list[TaskRead]:
    return await list_tasks(db, user.id)


@router.post("", response_model=TaskRead, status_code=status.HTTP_201_CREATED)
async def submit_task(
    payload: TaskCreate,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> TaskRead:
    try:
        result = await create_task(db, user.id, payload)
    except (ToolInputError, LookupError, PermissionError, ValueError, TaskConflictError) as exc:
        raise _as_http_error(exc) from exc
    await record_audit(
        db,
        request,
        user_id=user.id,
        action="task.submitted",
        target_type="task",
        target_id=result.id,
        details={
            "tool": result.tool,
            "status": result.status,
            "requires_confirmation": result.requires_confirmation,
        },
    )
    await db.commit()
    return result


@router.post("/{task_id}/confirm", response_model=TaskRead)
async def confirm_pending_task(
    task_id: str,
    payload: TaskConfirm,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> TaskRead:
    try:
        result = await confirm_task(db, user.id, task_id)
    except (ToolInputError, LookupError, PermissionError, ValueError, TaskConflictError) as exc:
        raise _as_http_error(exc) from exc
    await record_audit(
        db,
        request,
        user_id=user.id,
        action="task.confirmed",
        target_type="task",
        target_id=result.id,
        details={"tool": result.tool, "status": result.status},
    )
    await db.commit()
    return result


@router.delete("/{task_id}", status_code=status.HTTP_204_NO_CONTENT)
async def cancel_pending_task(
    task_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Response:
    try:
        await cancel_task(db, user.id, task_id)
    except (LookupError, TaskConflictError) as exc:
        raise _as_http_error(exc) from exc
    await record_audit(
        db,
        request,
        user_id=user.id,
        action="task.cancelled",
        target_type="task",
        target_id=task_id,
        details={"status": "cancelled"},
    )
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
