"""HTTP text conversation endpoint."""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import get_settings
from ..database import get_db
from ..dependencies import get_ai_service, get_current_user
from ..models import AuditLog, User, new_id
from ..schemas import ChatRequest, ChatResponse
from ..services.ai.base import AIService, AIServiceError
from ..services.conversation import add_message, get_or_create_conversation, load_context
from ..services.language import parse_language_model_map, resolve_llm_model

router = APIRouter(prefix="/api/v1", tags=["chat"])
settings = get_settings()


@router.post("/chat", response_model=ChatResponse)
async def chat(
    payload: ChatRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    ai_service: AIService = Depends(get_ai_service),
) -> ChatResponse:
    try:
        conversation = await get_or_create_conversation(
            db, user.id, payload.conversation_id, payload.message
        )
    except LookupError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    await add_message(
        db,
        conversation_id=conversation.id,
        user_id=user.id,
        role="user",
        content=payload.message,
    )
    # Commit before the slow local LLM call: holding a SQLite write transaction
    # across inference blocks other users' writes and causes "database is locked".
    await db.commit()
    context = await load_context(db, conversation.id, user.id)
    model = resolve_llm_model(
        payload.language,
        mapping=parse_language_model_map(settings.llm_models_by_language),
        default_model=settings.ollama_model,
    )
    try:
        result = await ai_service.generate(context, model=model)
    except AIServiceError as exc:
        await db.rollback()
        raise HTTPException(status_code=502, detail=str(exc)) from exc

    answer = result.text.strip() or "I could not generate a response."
    assistant_message = await add_message(
        db,
        conversation_id=conversation.id,
        user_id=user.id,
        role="assistant",
        content=answer,
        metadata_json=json.dumps({"provider": result.provider, "model": result.model}),
    )
    db.add(
        AuditLog(
            id=new_id(),
            user_id=user.id,
            action="chat.completed",
            target_type="conversation",
            target_id=conversation.id,
            correlation_id=getattr(request.state, "correlation_id", None),
            details_json=json.dumps({"message_id": assistant_message.id}),
            ip_address=request.client.host if request.client else None,
        )
    )
    await db.commit()
    return ChatResponse(
        conversation_id=conversation.id,
        message_id=assistant_message.id,
        content=answer,
        model=result.model,
        provider=result.provider,
        elapsed_ms=round(result.elapsed_ms, 2),
    )
