"""Health endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import get_settings
from ..database import get_db
from ..dependencies import get_stt_service
from ..schemas import AIHealthResponse, HealthResponse
from ..services.stt.base import STTService

router = APIRouter(prefix="/api/v1/health", tags=["health"])


@router.get("", response_model=HealthResponse)
async def health(
    request: Request,
    db: AsyncSession = Depends(get_db),
    stt: STTService = Depends(get_stt_service),
) -> HealthResponse:
    settings = get_settings()
    try:
        await db.execute(text("SELECT 1"))
        database = "ok"
    except Exception:
        database = "unavailable"

    tts = "not_implemented" if settings.tts_provider == "none" else "configured"
    stt_result = await stt.check_health()
    speech_recognition = "ok" if stt_result.available else "unavailable"
    return HealthResponse(
        status="ok" if database == "ok" else "degraded",
        checks={
            "database": database,
            "authentication": "ok",
            "text_to_speech": tts,
            "speech_recognition": speech_recognition,
        },
        configuration=settings.public_dict(),
    )


@router.get("/ai", response_model=AIHealthResponse)
async def ai_health(request: Request) -> AIHealthResponse:
    service = request.app.state.ai_service
    result = await service.check_health()
    return AIHealthResponse(
        provider=service.provider_name,
        available=result.available,
        detail=result.detail,
        model=result.model,
    )
