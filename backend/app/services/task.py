"""Phase 8 task execution service.

Only tools present in the runtime allow-list can be planned. Mutating tools
are stored as pending side-effect plans and are executed only by a separate
authenticated confirmation request. No shell, arbitrary Python, or unrestricted
database access is exposed.
"""

from __future__ import annotations

import json
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import PROJECT_ROOT, get_settings
from ..models import (
    Conversation,
    Memory,
    Message,
    Reminder,
    TaskRecord,
    new_id,
    utcnow,
)
from ..schemas import TaskCreate, TaskRead
from .memory import ensure_settings

_RUNTIME_DIR = PROJECT_ROOT / "nai-runtime"
if str(_RUNTIME_DIR) not in sys.path:
    sys.path.insert(0, str(_RUNTIME_DIR))

from task_engine.tools import (  # noqa: E402
    MAX_SUMMARY_ITEMS,
    ToolInputError,
    get_definition,
    list_tools,
    plan_tool,
    validate_arguments,
)

PENDING_STATUS = "awaiting_confirmation"
TASK_HISTORY_LIMIT = 50


class TaskConflictError(Exception):
    """The task is no longer in the state required for the operation."""


def available_tools() -> list[dict[str, Any]]:
    return list_tools()


def _requires_confirmation(tool: str) -> bool:
    try:
        return get_definition(tool).requires_confirmation
    except ToolInputError:
        return True


def _to_read(record: TaskRecord, result: dict[str, Any] | None = None) -> TaskRead:
    return TaskRead(
        id=record.id,
        tool=record.kind,
        status=record.status,
        requires_confirmation=_requires_confirmation(record.kind),
        result=result,
        created_at=record.created_at,
        updated_at=record.updated_at,
    )


async def _get_owned_task(db: AsyncSession, user_id: str, task_id: str) -> TaskRecord:
    result = await db.execute(
        select(TaskRecord).where(TaskRecord.id == task_id, TaskRecord.user_id == user_id)
    )
    task = result.scalar_one_or_none()
    if task is None:
        raise LookupError("Task not found")
    return task


async def _summary_context(
    db: AsyncSession, user_id: str, tool: str, arguments: dict[str, Any]
) -> dict[str, Any]:
    if tool != "conversation.summary":
        return {}
    normalised = validate_arguments(tool, arguments)
    conversation_id = normalised.get("conversation_id")
    statement = select(Message.role, Message.content).where(Message.user_id == user_id)
    if conversation_id:
        owned = await db.execute(
            select(Conversation.id).where(
                Conversation.id == conversation_id, Conversation.user_id == user_id
            )
        )
        if owned.scalar_one_or_none() is None:
            raise LookupError("Conversation not found")
        statement = statement.where(Message.conversation_id == conversation_id)
    statement = statement.order_by(Message.created_at.desc()).limit(MAX_SUMMARY_ITEMS)
    rows = (await db.execute(statement)).all()
    messages = [
        {"role": role, "content": content} for role, content in reversed(rows)
    ]
    return {"messages": messages}


async def _execute_side_effect(
    db: AsyncSession, user_id: str, effect: dict[str, Any]
) -> dict[str, Any]:
    effect_type = effect.get("type")
    if effect_type == "create_reminder":
        due_at = effect.get("due_at")
        parsed_due = None
        if due_at:
            parsed_due = datetime.fromisoformat(str(due_at).replace("Z", "+00:00"))
            if parsed_due.tzinfo is None:
                raise ValueError("Invalid reminder time")
        reminder = Reminder(
            id=new_id(),
            user_id=user_id,
            content=str(effect["content"]),
            due_at=parsed_due,
            completed_at=None,
            created_at=utcnow(),
        )
        db.add(reminder)
        await db.flush()
        return {"reminder_id": reminder.id, "created": True}

    if effect_type == "create_memory":
        settings = await ensure_settings(db, user_id)
        if not settings.memory_enabled:
            raise PermissionError("Memory storage is disabled")
        memory = Memory(
            id=new_id(),
            user_id=user_id,
            memory_type=str(effect["memory_type"]),
            content=str(effect["content"]),
            source_message_id=None,
            created_at=utcnow(),
        )
        db.add(memory)
        await db.flush()
        return {"memory_id": memory.id, "created": True}

    raise ValueError("Task side effect is not supported")


async def create_task(db: AsyncSession, user_id: str, payload: TaskCreate) -> TaskRead:
    definition = get_definition(payload.tool)
    context = await _summary_context(db, user_id, payload.tool, payload.arguments)
    plan = plan_tool(payload.tool, payload.arguments, context)

    if definition.requires_confirmation:
        if plan.side_effect is None:
            raise ValueError("Confirmable tool did not produce a side-effect plan")
        settings = get_settings()
        pending = await db.execute(
            select(func.count())
            .select_from(TaskRecord)
            .where(TaskRecord.user_id == user_id, TaskRecord.status == PENDING_STATUS)
        )
        if (pending.scalar_one() or 0) >= settings.task_max_pending:
            raise PermissionError("Too many tasks awaiting confirmation")
        if plan.side_effect["type"] == "create_memory":
            user_settings = await ensure_settings(db, user_id)
            if not user_settings.memory_enabled:
                raise PermissionError("Memory storage is disabled")
        task = TaskRecord(
            id=new_id(),
            user_id=user_id,
            kind=payload.tool,
            status=PENDING_STATUS,
            payload_json=json.dumps(plan.side_effect, sort_keys=True),
            created_at=utcnow(),
            updated_at=utcnow(),
        )
        db.add(task)
        await db.flush()
        return _to_read(task)

    task = TaskRecord(
        id=new_id(),
        user_id=user_id,
        kind=payload.tool,
        status="completed",
        payload_json="{}",
        created_at=utcnow(),
        updated_at=utcnow(),
    )
    db.add(task)
    await db.flush()
    return _to_read(task, plan.result)


async def confirm_task(db: AsyncSession, user_id: str, task_id: str) -> TaskRead:
    task = await _get_owned_task(db, user_id, task_id)
    if task.status != PENDING_STATUS:
        raise TaskConflictError("Task is not awaiting confirmation")

    claimed = await db.execute(
        update(TaskRecord)
        .where(
            TaskRecord.id == task_id,
            TaskRecord.user_id == user_id,
            TaskRecord.status == PENDING_STATUS,
        )
        .values(status="running", updated_at=utcnow())
    )
    if claimed.rowcount != 1:
        raise TaskConflictError("Task is not awaiting confirmation")

    try:
        stored = json.loads(task.payload_json)
        if not isinstance(stored, dict):
            raise ValueError("Stored task payload is invalid")
        expected_type = {
            "reminder.create": "create_reminder",
            "note.create": "create_memory",
        }.get(task.kind)
        if expected_type is None or stored.get("type") != expected_type:
            raise ToolInputError("Stored task side effect is not allow-listed")
        arguments = {
            key: value for key, value in stored.items() if key not in {"type", "due_at"}
        }
        if stored.get("due_at") is not None:
            arguments["due_at"] = stored["due_at"]
        plan = plan_tool(task.kind, arguments)
        if plan.side_effect is None:
            raise ValueError("Task has no executable side effect")
        result = await _execute_side_effect(db, user_id, plan.side_effect)
    except (ToolInputError, ValueError, LookupError, PermissionError):
        await db.execute(
            update(TaskRecord)
            .where(TaskRecord.id == task_id, TaskRecord.user_id == user_id)
            .values(status="failed", payload_json="{}", updated_at=utcnow())
        )
        await db.commit()
        raise

    await db.execute(
        update(TaskRecord)
        .where(TaskRecord.id == task_id, TaskRecord.user_id == user_id)
        .values(status="completed", payload_json="{}", updated_at=utcnow())
    )
    await db.flush()
    task.status = "completed"
    task.updated_at = utcnow()
    task.payload_json = "{}"
    return _to_read(task, result)


async def cancel_task(db: AsyncSession, user_id: str, task_id: str) -> None:
    task = await _get_owned_task(db, user_id, task_id)
    if task.status != PENDING_STATUS:
        raise TaskConflictError("Task is not awaiting confirmation")
    cancelled = await db.execute(
        update(TaskRecord)
        .where(
            TaskRecord.id == task_id,
            TaskRecord.user_id == user_id,
            TaskRecord.status == PENDING_STATUS,
        )
        .values(status="cancelled", payload_json="{}", updated_at=utcnow())
    )
    if cancelled.rowcount != 1:
        raise TaskConflictError("Task is not awaiting confirmation")
    await db.flush()


async def list_tasks(db: AsyncSession, user_id: str) -> list[TaskRead]:
    result = await db.execute(
        select(TaskRecord)
        .where(TaskRecord.user_id == user_id)
        .order_by(TaskRecord.created_at.desc(), TaskRecord.id.desc())
        .limit(TASK_HISTORY_LIMIT)
    )
    return [_to_read(record) for record in result.scalars().all()]
