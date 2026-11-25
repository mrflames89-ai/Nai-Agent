"""Per-user memory storage, retrieval, permissions, and retention.

Every query is scoped to the authenticated user. Memory content is never
logged here; API routers write metadata-only audit records. The existing
`Memory` and `UserSettings` tables are reused because this project has no
Alembic migration step and `create_all()` does not alter live databases.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import Memory, Message, UserSettings, new_id, utcnow
from ..schemas import MemoryCreate, MemoryUpdate, UserSettingsUpdate

DEFAULT_THEME = "system"
DEFAULT_RETENTION_DAYS = 30
MAX_MEMORIES = 200


def _as_utc(value: datetime) -> datetime:
    """SQLite may return naive datetimes; compare everything as UTC."""

    return value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)


def retention_cutoff(settings: UserSettings) -> datetime:
    return utcnow() - timedelta(days=settings.retention_days)


def _is_visible(created_at: datetime, cutoff: datetime) -> bool:
    return _as_utc(created_at) >= cutoff


def _settings_defaults(user_id: str) -> dict[str, object]:
    return {
        "user_id": user_id,
        "theme": DEFAULT_THEME,
        "memory_enabled": True,
        "microphone_enabled": False,
        "audio_storage_enabled": False,
        "retention_days": DEFAULT_RETENTION_DAYS,
    }


async def ensure_settings(db: AsyncSession, user_id: str) -> UserSettings:
    """Return settings, creating defaults on first use for existing users.

    The browser loads settings, memories, and the profile in parallel, so
    first-use creation must tolerate concurrent requests for the same user.
    ``ON CONFLICT DO NOTHING`` keeps one row without serialising requests.
    """

    result = await db.execute(select(UserSettings).where(UserSettings.user_id == user_id))
    settings = result.scalar_one_or_none()
    if settings is None:
        values = _settings_defaults(user_id)
        dialect = db.get_bind().dialect.name
        insert_fn = pg_insert if dialect == "postgresql" else sqlite_insert
        statement = (
            insert_fn(UserSettings)
            .values(**values)
            .on_conflict_do_nothing(index_elements=["user_id"])
        )
        try:
            await db.execute(statement)
        except IntegrityError:
            # Fallback for other SQLAlchemy dialects without upsert support.
            await db.rollback()
        result = await db.execute(
            select(UserSettings).where(UserSettings.user_id == user_id)
        )
        settings = result.scalar_one_or_none()
        if settings is None:
            raise RuntimeError("Could not initialise user settings")
    # Raw audio storage is not implemented and must never be enabled by legacy rows.
    settings.audio_storage_enabled = False
    await db.flush()
    return settings


async def update_settings(
    db: AsyncSession, user_id: str, payload: UserSettingsUpdate
) -> UserSettings:
    settings = await ensure_settings(db, user_id)
    for field in ("theme", "memory_enabled", "retention_days"):
        if field in payload.model_fields_set:
            setattr(settings, field, getattr(payload, field))
    settings.audio_storage_enabled = False
    await db.flush()
    return settings


async def _verify_source_message(
    db: AsyncSession, user_id: str, message_id: str | None
) -> None:
    if not message_id:
        return
    result = await db.execute(
        select(Message.id).where(Message.id == message_id, Message.user_id == user_id)
    )
    if result.scalar_one_or_none() is None:
        # Use the same 404 as an unknown memory so ownership is not disclosed.
        raise LookupError("Source message not found")


async def _get_owned_memory(db: AsyncSession, user_id: str, memory_id: str) -> Memory:
    result = await db.execute(
        select(Memory).where(Memory.id == memory_id, Memory.user_id == user_id)
    )
    memory = result.scalar_one_or_none()
    if memory is None:
        raise LookupError("Memory not found")
    return memory


async def create_memory(db: AsyncSession, user_id: str, payload: MemoryCreate) -> Memory:
    settings = await ensure_settings(db, user_id)
    if not settings.memory_enabled:
        raise PermissionError("Memory storage is disabled")
    await _verify_source_message(db, user_id, payload.source_message_id)

    memory = Memory(
        id=new_id(),
        user_id=user_id,
        memory_type=payload.memory_type,
        content=payload.content,
        source_message_id=payload.source_message_id,
        created_at=utcnow(),
    )
    db.add(memory)
    await db.flush()
    return memory


async def list_memories(db: AsyncSession, user_id: str) -> list[Memory]:
    settings = await ensure_settings(db, user_id)
    cutoff = retention_cutoff(settings)
    result = await db.execute(
        select(Memory)
        .where(Memory.user_id == user_id)
        .order_by(Memory.created_at.desc(), Memory.id.desc())
    )
    visible = [item for item in result.scalars().all() if _is_visible(item.created_at, cutoff)]
    return visible[:MAX_MEMORIES]


async def get_memory(
    db: AsyncSession, user_id: str, memory_id: str
) -> Memory:
    settings = await ensure_settings(db, user_id)
    memory = await _get_owned_memory(db, user_id, memory_id)
    if not _is_visible(memory.created_at, retention_cutoff(settings)):
        raise LookupError("Memory not found")
    return memory


async def update_memory(
    db: AsyncSession, user_id: str, memory_id: str, payload: MemoryUpdate
) -> Memory:
    settings = await ensure_settings(db, user_id)
    if not settings.memory_enabled:
        raise PermissionError("Memory storage is disabled")
    memory = await get_memory(db, user_id, memory_id)

    if "source_message_id" in payload.model_fields_set:
        await _verify_source_message(db, user_id, payload.source_message_id)
    for field in ("content", "memory_type", "source_message_id"):
        if field in payload.model_fields_set:
            setattr(memory, field, getattr(payload, field))
    await db.flush()
    return memory


async def delete_memory(db: AsyncSession, user_id: str, memory_id: str) -> Memory:
    # Deletion is allowed even while memory creation is disabled so users can
    # remove stored data. Expired memories remain deletable until purged.
    memory = await _get_owned_memory(db, user_id, memory_id)
    await db.delete(memory)
    await db.flush()
    return memory


async def clear_memories(db: AsyncSession, user_id: str) -> int:
    result = await db.execute(delete(Memory).where(Memory.user_id == user_id))
    await db.flush()
    return result.rowcount or 0


async def purge_expired(db: AsyncSession, user_id: str) -> tuple[int, int]:
    """Delete memories older than the user's retention window.

    Returns ``(deleted_count, retention_days)``.
    """

    settings = await ensure_settings(db, user_id)
    cutoff = retention_cutoff(settings)
    result = await db.execute(
        select(Memory.id, Memory.created_at).where(Memory.user_id == user_id)
    )
    expired_ids = [
        memory_id
        for memory_id, created_at in result.all()
        if not _is_visible(created_at, cutoff)
    ]
    if expired_ids:
        await db.execute(
            delete(Memory).where(
                Memory.user_id == user_id, Memory.id.in_(expired_ids)
            )
        )
        await db.flush()
    return len(expired_ids), settings.retention_days
