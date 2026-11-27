"""Authenticated text-to-speech endpoint backed by the local Sesame service."""

from __future__ import annotations

import json

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_db
from ..dependencies import get_current_user
from ..models import AuditLog, User, new_id
from ..services.tts.base import TTSService, TTSServiceError

router = APIRouter(prefix="/api/v1/tts", tags=["tts"])


class SynthesisRequest(BaseModel):
    text: str = Field(min_length=1, max_length=1000)
    language: str | None = Field(default=None, max_length=32)


@router.post("/synthesize")
async def synthesize_speech(
    payload: SynthesisRequest,
    request: Request,
    db: AsyncSession = Depends(get_db),
    user: User = Depends(get_current_user),
) -> Response:
    service: TTSService = request.app.state.tts_service
    try:
        result = await service.synthesize(payload.text, language=payload.language)
    except TTSServiceError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE, detail=str(exc)
        ) from exc

    # Metadata only: request text and audio bytes are never written to the DB.
    db.add(
        AuditLog(
            id=new_id(),
            user_id=user.id,
            action="tts.synthesized",
            target_type="user",
            target_id=user.id,
            correlation_id=getattr(request.state, "correlation_id", None),
            details_json=json.dumps(
                {
                    "provider": result.provider,
                    "model": result.model,
                    "text_chars": len(payload.text),
                    "language": payload.language,
                }
            ),
            ip_address=request.client.host if request.client else None,
        )
    )
    await db.commit()
    return Response(
        content=result.audio,
        media_type=result.content_type,
        headers={"X-TTS-Provider": result.provider},
    )
