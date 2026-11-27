"""NAI backend gateway application."""

from __future__ import annotations

import asyncio
import json
import logging
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Request, WebSocket, WebSocketDisconnect
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession

from .api import admin, auth, chat, conversations, health, languages, memory, speech, tasks, tts
from .api import wake_word as wake_word_api
from .api import settings as settings_api
from . import config
from .config import get_settings
from .database import get_db, init_db
from .dependencies import authenticate_token
from .models import AuditLog, User, new_id
from .schemas import ChatRequest
from .services.ai.base import AIService, AIServiceError
from .services.ai.factory import create_ai_service
from .services.conversation import add_message, get_or_create_conversation, load_context
from .services.language import parse_language_model_map, resolve_llm_model
from .services.models.manager import ModelManager
from .services.stt.factory import create_stt_service
from .services.tts.factory import create_tts_service
from .services.wake_word.factory import create_wake_word_service

logger = logging.getLogger("nai")
settings = get_settings()
settings.require_production_secrets()


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    await init_db()
    app.state.ai_service = create_ai_service(settings)
    app.state.stt_service = create_stt_service(settings)
    app.state.tts_service = create_tts_service(settings)
    app.state.wake_word_service = create_wake_word_service(settings)
    app.state.model_manager = ModelManager(
        config.resolve_project_path(settings.model_root),
        max_download_bytes=settings.model_max_download_bytes,
        min_free_bytes=settings.model_min_free_bytes,
    )
    app.state.stt_semaphore = asyncio.Semaphore(settings.stt_max_concurrent)
    logger.info(
        "NAI gateway started with provider=%s, stt=%s, and wake_word=%s",
        settings.ai_provider,
        settings.stt_provider,
        settings.wake_word_provider,
    )
    yield
    close = getattr(app.state.ai_service, "aclose", None)
    if close is not None:
        await close()
    close_stt = getattr(app.state.stt_service, "aclose", None)
    if close_stt is not None:
        await close_stt()
    close_tts = getattr(app.state.tts_service, "aclose", None)
    if close_tts is not None:
        await close_tts()


app = FastAPI(
    title="NAI Gateway",
    version=settings.app_version,
    description="Local FastAPI gateway for the NAI assistant",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def correlation_id_middleware(request: Request, call_next):
    correlation_id = request.headers.get("x-request-id") or uuid.uuid4().hex
    request.state.correlation_id = correlation_id
    response = await call_next(request)
    response.headers["X-Request-ID"] = correlation_id
    return response


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content={
            "detail": "Invalid request",
            "correlation_id": getattr(request.state, "correlation_id", None),
        },
    )


@app.exception_handler(Exception)
async def unexpected_error_handler(request: Request, exc: Exception) -> JSONResponse:
    logger.exception("Unhandled error", exc_info=exc)
    return JSONResponse(
        status_code=500,
        content={
            "detail": "Internal server error",
            "correlation_id": getattr(request.state, "correlation_id", None),
        },
    )


app.include_router(health.router)
app.include_router(auth.router)
app.include_router(chat.router)
app.include_router(conversations.router)
app.include_router(speech.router)
app.include_router(tts.router)
app.include_router(settings_api.router)
app.include_router(memory.router)
app.include_router(tasks.router)
app.include_router(admin.router)
app.include_router(languages.router)
app.include_router(wake_word_api.router)


@app.websocket("/ws/chat")
async def websocket_chat(
    websocket: WebSocket,
    db: AsyncSession = Depends(get_db),
) -> None:
    await websocket.accept()
    token = websocket.query_params.get("token")
    try:
        user: User = await authenticate_token(token, db)
    except Exception:
        await websocket.send_json({"type": "error", "message": "Authentication required"})
        await websocket.close(code=1008)
        return

    ai_service: AIService = websocket.app.state.ai_service
    correlation_id = uuid.uuid4().hex
    try:
        while True:
            raw = await websocket.receive_json()
            try:
                # WebSocket clients send `content`; the shared chat schema uses `message`.
                ws_payload = dict(raw) if isinstance(raw, dict) else {}
                if "message" not in ws_payload and "content" in ws_payload:
                    ws_payload["message"] = ws_payload.pop("content")
                payload = ChatRequest.model_validate(ws_payload)
            except ValidationError:
                await websocket.send_json({"type": "error", "message": "Invalid chat message"})
                continue

            try:
                conversation = await get_or_create_conversation(
                    db, user.id, payload.conversation_id, payload.message
                )
                await add_message(
                    db,
                    conversation_id=conversation.id,
                    user_id=user.id,
                    role="user",
                    content=payload.message,
                )
                # Release the SQLite write lock before long local generation.
                await db.commit()
                context = await load_context(db, conversation.id, user.id)
                model = resolve_llm_model(
                    payload.language,
                    mapping=parse_language_model_map(settings.llm_models_by_language),
                    default_model=settings.ollama_model,
                )
                chunks: list[str] = []
                async for delta in ai_service.stream(context, model=model):
                    chunks.append(delta)
                    await websocket.send_json({"type": "token", "content": delta})
                answer = "".join(chunks).strip() or "I could not generate a response."
                assistant_message = await add_message(
                    db,
                    conversation_id=conversation.id,
                    user_id=user.id,
                    role="assistant",
                    content=answer,
                )
                db.add(
                    AuditLog(
                        id=new_id(),
                        user_id=user.id,
                        action="chat.stream_completed",
                        target_type="conversation",
                        target_id=conversation.id,
                        correlation_id=correlation_id,
                        details_json=json.dumps({"message_id": assistant_message.id}),
                    )
                )
                await db.commit()
                await websocket.send_json(
                    {
                        "type": "done",
                        "conversation_id": conversation.id,
                        "message_id": assistant_message.id,
                        "content": answer,
                    }
                )
            except LookupError as exc:
                await db.rollback()
                await websocket.send_json({"type": "error", "message": str(exc)})
            except AIServiceError as exc:
                await db.rollback()
                await websocket.send_json({"type": "error", "message": str(exc)})
            except Exception:
                await db.rollback()
                logger.exception("WebSocket chat failure")
                await websocket.send_json({"type": "error", "message": "Internal server error"})
    except WebSocketDisconnect:
        return
