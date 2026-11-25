"""Metadata-only audit helpers shared by newer API routers.

Audit records must never contain message, memory, audio, password, or token
content. The deny-list is a second line of defence; callers still pass only
explicit whitelisted metadata.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

from fastapi import Request
from sqlalchemy.ext.asyncio import AsyncSession

from .models import AuditLog, new_id

_SENSITIVE_KEYS = frozenset(
    {
        "audio",
        "content",
        "memory_content",
        "password",
        "raw_audio",
        "secret",
        "text",
        "token",
        "transcript",
    }
)


def sanitise_details(details: Mapping[str, Any] | None) -> dict[str, Any]:
    """Keep only non-sensitive metadata keys."""

    if not details:
        return {}
    return {
        key: value
        for key, value in details.items()
        if key.lower() not in _SENSITIVE_KEYS
    }


async def record_audit(
    db: AsyncSession,
    request: Request,
    *,
    user_id: str | None,
    action: str,
    target_type: str | None = None,
    target_id: str | None = None,
    details: Mapping[str, Any] | None = None,
) -> AuditLog:
    """Add an audit row without committing; the caller owns the transaction."""

    entry = AuditLog(
        id=new_id(),
        user_id=user_id,
        action=action,
        target_type=target_type,
        target_id=target_id,
        correlation_id=getattr(request.state, "correlation_id", None),
        details_json=json.dumps(sanitise_details(details), sort_keys=True),
        ip_address=request.client.host if request.client else None,
    )
    db.add(entry)
    return entry
