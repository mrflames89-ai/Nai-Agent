"""Authenticated local speech-to-text endpoints.

Uploaded audio is validated, transcribed in memory/temporary files, and never
persisted. No raw audio bytes are written to logs or audit records.
"""

from __future__ import annotations

import asyncio
import json

from fastapi import APIRouter, Depends, File, Form, HTTPException, Request, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import get_settings
from ..database import get_db
from ..dependencies import get_current_user, get_stt_service
from ..models import AuditLog, User, new_id
from ..schemas import STTHealthResponse, TranscriptionResponse
from ..security import InMemoryRateLimiter
from ..services.language import LanguageError, analyse_text, resolve_asr_route
from ..services.stt.audio import ALLOWED_WAV_CONTENT_TYPES, validate_pcm_wav
from ..services.stt.base import STTService, STTServiceError

router = APIRouter(prefix="/api/v1", tags=["speech"])
settings = get_settings()
_transcription_limiter = InMemoryRateLimiter(
    settings.stt_rate_limit, settings.stt_rate_window_seconds
)


@router.post("/speech/transcribe", response_model=TranscriptionResponse)
async def transcribe_speech(
    request: Request,
    audio: UploadFile = File(...),
    language: str | None = Form(default=None, max_length=32),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    service: STTService = Depends(get_stt_service),
) -> TranscriptionResponse:
    if not _transcription_limiter.allow(user.id):
        raise HTTPException(status_code=429, detail="Too many transcription requests")
    try:
        route = resolve_asr_route(
            language,
            configured=settings.stt_language,
            verified_languages=settings.stt_verified_language_set,
        )
    except LanguageError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    if audio.content_type not in ALLOWED_WAV_CONTENT_TYPES:
        raise HTTPException(status_code=415, detail="Upload must be a PCM WAV audio file")

    data = await audio.read(settings.stt_max_upload_bytes + 1)
    if len(data) > settings.stt_max_upload_bytes:
        raise HTTPException(status_code=413, detail="Audio upload exceeds the size limit")
    try:
        validated = validate_pcm_wav(
            data,
            max_bytes=settings.stt_max_upload_bytes,
            max_duration_seconds=settings.stt_max_duration_seconds,
        )
    except STTServiceError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    semaphore: asyncio.Semaphore | None = getattr(request.app.state, "stt_semaphore", None)
    if semaphore is None:
        semaphore = asyncio.Semaphore(settings.stt_max_concurrent)
        request.app.state.stt_semaphore = semaphore
    try:
        await asyncio.wait_for(
            semaphore.acquire(), timeout=settings.stt_queue_timeout_seconds
        )
    except TimeoutError as exc:
        raise HTTPException(status_code=503, detail="Transcription queue is full") from exc

    try:
        result = await service.transcribe(validated.data, language=route.language)
    except STTServiceError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    finally:
        semaphore.release()

    analysis = analyse_text(result.text)
    db.add(
        AuditLog(
            id=new_id(),
            user_id=user.id,
            action="speech.transcribed",
            target_type="user",
            target_id=user.id,
            correlation_id=getattr(request.state, "correlation_id", None),
            details_json=json.dumps(
                {
                    "provider": result.provider,
                    "model": result.model,
                    "audio_duration_seconds": result.audio_duration_seconds,
                    "real_time_factor": result.real_time_factor,
                    "language_source": route.source,
                    "language_verified": route.verified,
                    "code_switch_suspected": analysis["code_switch_suspected"],
                }
            ),
            ip_address=request.client.host if request.client else None,
        )
    )
    await db.commit()
    return TranscriptionResponse(
        text=result.text,
        provider=result.provider,
        model=result.model,
        language=result.language,
        audio_duration_seconds=result.audio_duration_seconds,
        elapsed_ms=round(result.elapsed_ms, 2),
        real_time_factor=result.real_time_factor,
        language_source=route.source,
        language_verified=route.verified,
        fallback_reason=route.fallback_reason,
        detected_language=None,
        code_switch_suspected=bool(analysis["code_switch_suspected"]),
        diacritics_present=bool(analysis["diacritics_present"]),
        normalisation=str(analysis["normalisation"]),
    )


@router.get("/health/stt", response_model=STTHealthResponse)
async def stt_health(service: STTService = Depends(get_stt_service)) -> STTHealthResponse:
    result = await service.check_health()
    return STTHealthResponse(
        provider=result.provider,
        available=result.available,
        detail=result.detail,
        model=result.model,
    )
