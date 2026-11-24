"""Conversation history endpoints, scoped to the authenticated user."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..dependencies import get_current_user
from ..models import User
from ..schemas import ConversationSummary, MessageRead
from ..services.conversation import get_messages, list_conversations

router = APIRouter(prefix="/api/v1/conversations", tags=["conversations"])


@router.get("", response_model=list[ConversationSummary])
async def conversations(
    db: AsyncSession = Depends(get_db), user: User = Depends(get_current_user)
) -> list[ConversationSummary]:
    return [ConversationSummary.model_validate(item) for item in await list_conversations(db, user.id)]


@router.get("/{conversation_id}/messages", response_model=list[MessageRead])
async def messages(
    conversation_id: str,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> list[MessageRead]:
    try:
        return await get_messages(db, conversation_id, user.id)
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
