"""Authenticated, metadata-only wake-word evaluation and public health.

Phase 6 has no verified detector. Uploaded WAV files are validated in memory
and never persisted; responses state that no activation or false-alarm metric
has been measured. No audio bytes enter logs or audit records.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from sqlalchemy.ext.asyncio import AsyncSession

from ..audit import record_audit
from ..config import get_settings
from ..database import get_db
from ..dependencies import get_current_user, get_wake_word_service
from ..models import User
from ..schemas import WakeWordEvaluationResponse, WakeWordHealthResponse
from ..security import InMemoryRateLimiter
from ..services.stt.audio import ALLOWED_WAV_CONTENT_TYPES
from ..services.wake_word.base import WakeWordService, WakeWordServiceError

router = APIRouter(prefix="/api/v1", tags=["wake word"])
settings = get_settings()
_evaluation_limiter = InMemoryRateLimiter(
    settings.wake_word_rate_limit, settings.wake_word_rate_window_seconds
)


@router.post("/wake-word/evaluate", response_model=WakeWordEvaluationResponse)
async def evaluate_wake_word(
    request: Request,
    audio: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
    service: WakeWordService = Depends(get_wake_word_service),
) -> WakeWordEvaluationResponse:
    if not _evaluation_limiter.allow(user.id):
        raise HTTPException(status_code=429, detail="Too many wake-word evaluation requests")
    if audio.content_type not in ALLOWED_WAV_CONTENT_TYPES:
        raise HTTPException(status_code=415, detail="Upload must be a PCM WAV audio file")

    data = await audio.read(settings.wake_word_max_upload_bytes + 1)
    if len(data) > settings.wake_word_max_upload_bytes:
        raise HTTPException(status_code=413, detail="Wake-word audio exceeds the size limit")
    try:
        result = await service.evaluate(data)
    except WakeWordServiceError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    await record_audit(
        db,
        request,
        user_id=user.id,
        action="wake_word.evaluated",
        target_type="user",
        target_id=user.id,
        details={
            "provider": result.provider,
            "model": result.model,
            "status": result.status,
            "detected": result.detected,
            "audio_duration_seconds": result.audio_duration_seconds,
            "sample_rate": result.sample_rate,
            "channels": result.channels,
            "mock": result.metadata.get("mock", False),
        },
    )
    await db.commit()
    return WakeWordEvaluationResponse(
        provider=result.provider,
        model=result.model,
        phrase=result.phrase,
        status=result.status,
        available=result.available,
        detected=result.detected,
        confidence=result.confidence,
        detail=result.detail,
        audio_duration_seconds=result.audio_duration_seconds,
        sample_rate=result.sample_rate,
        channels=result.channels,
        elapsed_ms=round(result.elapsed_ms, 2),
        activation_tested=bool(result.metadata.get("activation_tested", False)),
        false_alarm_rate_measured=bool(
            result.metadata.get("false_alarm_rate_measured", False)
        ),
        metadata=result.metadata,
    )


@router.get("/health/wake-word", response_model=WakeWordHealthResponse)
async def wake_word_health(
    service: WakeWordService = Depends(get_wake_word_service),
) -> WakeWordHealthResponse:
    result = await service.check_health()
    return WakeWordHealthResponse(
        provider=result.provider,
        available=result.available,
        status=result.status,
        detail=result.detail,
        model=result.model,
        phrase=result.phrase,
        activation_tested=result.activation_tested,
        false_alarm_rate_measured=result.false_alarm_rate_measured,
    )
