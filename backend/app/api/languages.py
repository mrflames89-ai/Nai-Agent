"""Phase 11 language, model, and TTS status endpoints.

Model downloads are deliberately not exposed as an HTTP operation: they are
long-running, operator-controlled actions performed by ``scripts/manage_models.py``.
HTTP exposes read-only status plus admin-only verification, removal, and
isolated load/unload controls.
"""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from ..config import get_settings
from ..database import get_db
from ..dependencies import get_current_user, require_admin
from ..models import User
from ..schemas import (
    ASRRouteRead,
    LanguageCatalogRead,
    LanguageRead,
    ModelStatusRead,
    RuntimeActionRead,
    TTSHealthResponse,
)
from ..services.language import (
    IMPLEMENTED,
    LanguageError,
    language_catalog,
    normalise_language,
    parse_language_model_map,
    resolve_asr_route,
)
from ..services.models.manager import ModelManager, ModelManagerError
from ..services.tts.base import TTSService

router = APIRouter(prefix="/api/v1", tags=["languages"])
settings = get_settings()

_LANGUAGE_NOTES = [
    "Statuses describe verified routes in NAI, not model-card claims.",
    "Automatic language identification is not verified; 'auto' falls back to the configured English route.",
    "Manual language selection is honoured but marked unverified until local evidence exists.",
    "No TTS language is claimed: Sesame CSM is isolated and non-generating.",
    f"'{IMPLEMENTED}' is reserved for code that exists; UI labels alone never change a status.",
]


def _manager(request: Request) -> ModelManager:
    manager = getattr(request.app.state, "model_manager", None)
    if manager is None:
        raise HTTPException(status_code=503, detail="Model manager is not configured")
    return manager


@router.get("/languages", response_model=LanguageCatalogRead)
async def languages(
    configured_language: str | None = None,
    user: User = Depends(get_current_user),
) -> LanguageCatalogRead:
    try:
        language = normalise_language(configured_language, allow_auto=True) or settings.stt_language
        mapping = parse_language_model_map(settings.llm_models_by_language)
    except LanguageError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    route = resolve_asr_route(
        configured_language,
        configured=language,
        verified_languages=settings.stt_verified_language_set,
    )
    return LanguageCatalogRead(
        languages=[LanguageRead(**item.as_dict()) for item in language_catalog()],
        asr_route=ASRRouteRead(**route.as_dict()),
        configured_language=language,
        verified_asr_languages=sorted(settings.stt_verified_language_set),
        llm_models_by_language=mapping,
        default_llm_model=settings.ollama_model,
        notes=_LANGUAGE_NOTES,
    )


@router.get("/models", response_model=list[ModelStatusRead])
async def list_models(
    request: Request,
    user: User = Depends(get_current_user),
) -> list[ModelStatusRead]:
    return [ModelStatusRead(**item) for item in _manager(request).status()]


@router.post("/models/{artifact_id}/verify", response_model=ModelStatusRead)
async def verify_model(
    artifact_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
) -> ModelStatusRead:
    try:
        return ModelStatusRead(**_manager(request).verify(artifact_id))
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ModelManagerError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.delete("/models/{artifact_id}", response_model=ModelStatusRead)
async def remove_model(
    artifact_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
) -> ModelStatusRead:
    try:
        return ModelStatusRead(**_manager(request).remove(artifact_id))
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ModelManagerError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@router.post("/models/{artifact_id}/load", response_model=RuntimeActionRead)
async def load_model(
    artifact_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
) -> RuntimeActionRead:
    return _runtime_action(request, admin, artifact_id, "load")


@router.post("/models/{artifact_id}/unload", response_model=RuntimeActionRead)
async def unload_model(
    artifact_id: str,
    request: Request,
    db: AsyncSession = Depends(get_db),
    admin: User = Depends(require_admin),
) -> RuntimeActionRead:
    return _runtime_action(request, admin, artifact_id, "unload")


def _runtime_action(
    request: Request, admin: User, artifact_id: str, action: str
) -> RuntimeActionRead:
    try:
        manager = _manager(request)
        result = manager.load(artifact_id) if action == "load" else manager.unload(artifact_id)
    except KeyError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc
    except ModelManagerError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return RuntimeActionRead(**result)


@router.get("/health/tts", response_model=TTSHealthResponse)
async def tts_health(
    request: Request,
) -> TTSHealthResponse:
    service: TTSService = request.app.state.tts_service
    result = await service.check_health()
    return TTSHealthResponse(
        provider=result.provider,
        available=result.available,
        detail=result.detail,
        model=result.model,
    )
