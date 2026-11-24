"""Conversation persistence and context assembly (business logic, not API code)."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models import Conversation, Message, new_id
from ..schemas import MessageRead
from .ai.base import SYSTEM_PROMPT, ChatMessage

HISTORY_LIMIT = 12


def title_from_text(text: str) -> str:
    cleaned = " ".join(text.split())
    return cleaned[:77] + "..." if len(cleaned) > 80 else cleaned or "New conversation"


async def get_or_create_conversation(
    db: AsyncSession, user_id: str, conversation_id: str | None, first_message: str
) -> Conversation:
    if conversation_id:
        result = await db.execute(
            select(Conversation).where(
                Conversation.id == conversation_id, Conversation.user_id == user_id
            )
        )
        conversation = result.scalar_one_or_none()
        if conversation is None:
            raise LookupError("Conversation not found")
        return conversation

    conversation = Conversation(
        id=new_id(), user_id=user_id, title=title_from_text(first_message)
    )
    db.add(conversation)
    await db.flush()
    return conversation


async def add_message(
    db: AsyncSession,
    *,
    conversation_id: str,
    user_id: str,
    role: str,
    content: str,
    metadata_json: str = "{}",
) -> Message:
    message = Message(
        id=new_id(),
        conversation_id=conversation_id,
        user_id=user_id,
        role=role,
        content=content,
        metadata_json=metadata_json,
    )
    db.add(message)
    await db.flush()
    return message


async def load_context(
    db: AsyncSession, conversation_id: str, user_id: str, limit: int = HISTORY_LIMIT
) -> Sequence[ChatMessage]:
    result = await db.execute(
        select(Message)
        .where(
            Message.conversation_id == conversation_id,
            Message.user_id == user_id,
        )
        .order_by(Message.created_at.desc(), Message.id.desc())
        .limit(limit)
    )
    stored = list(reversed(result.scalars().all()))
    return [ChatMessage(role="system", content=SYSTEM_PROMPT)] + [
        ChatMessage(role=message.role, content=message.content) for message in stored
    ]


async def list_conversations(db: AsyncSession, user_id: str) -> list[Conversation]:
    result = await db.execute(
        select(Conversation)
        .where(Conversation.user_id == user_id)
        .order_by(Conversation.updated_at.desc())
    )
    return list(result.scalars().all())


async def get_messages(
    db: AsyncSession, conversation_id: str, user_id: str
) -> list[MessageRead]:
    owns = await db.execute(
        select(Conversation.id).where(
            Conversation.id == conversation_id, Conversation.user_id == user_id
        )
    )
    if owns.scalar_one_or_none() is None:
        raise LookupError("Conversation not found")
    result = await db.execute(
        select(Message)
        .where(Message.conversation_id == conversation_id, Message.user_id == user_id)
        .order_by(Message.created_at, Message.id)
    )
    return [MessageRead.model_validate(message) for message in result.scalars().all()]
