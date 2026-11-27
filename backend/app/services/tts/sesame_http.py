"""HTTP adapter to the loopback-only, fail-closed Sesame service.

The backend never imports torch or the CSM engine. Generation can only happen
inside the isolated .venv-sesame service, and only after that service finds
real local audio evidence. This adapter refuses non-loopback URLs and never
logs request text or tokens.
"""

from __future__ import annotations

from urllib.parse import urlparse

import httpx

from ...config import Settings, get_settings
from .base import TTSHealth, TTSService, TTSServiceError, TTSSynthesisResult

LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}


class SesameHTTPService(TTSService):
    provider_name = "sesame"

    def __init__(self, settings: Settings | None = None, client: httpx.AsyncClient | None = None) -> None:
        self.settings = settings or get_settings()
        parsed = urlparse(self.settings.sesame_service_url)
        if parsed.scheme != "http" or parsed.hostname not in LOOPBACK_HOSTS:
            raise TTSServiceError("Sesame service URL must be loopback HTTP only")
        self._base_url = self.settings.sesame_service_url.rstrip("/")
        self._client = client

    @property
    def model(self) -> str:
        return "sesame/csm-1b"

    def _headers(self) -> dict[str, str]:
        token = getattr(self.settings, "sesame_service_token", "")
        return {"Authorization": f"Bearer {token}"} if token else {}

    async def _get_client(self) -> httpx.AsyncClient:
        if self._client is None:
            self._client = httpx.AsyncClient(
                timeout=httpx.Timeout(self.settings.sesame_timeout_seconds, connect=5)
            )
        return self._client

    async def check_health(self) -> TTSHealth:
        try:
            client = await self._get_client()
            response = await client.get(
                f"{self._base_url}/health", headers=self._headers()
            )
        except httpx.HTTPError as exc:
            return TTSHealth(
                available=False,
                detail=f"Sesame service unavailable: {type(exc).__name__}",
                provider=self.provider_name,
                model=self.model,
            )
        if response.status_code != 200:
            return TTSHealth(
                available=False,
                detail=f"Sesame service health returned HTTP {response.status_code}",
                provider=self.provider_name,
                model=self.model,
            )
        try:
            body = response.json()
        except ValueError:
            return TTSHealth(
                available=False,
                detail="Sesame service health returned invalid JSON",
                provider=self.provider_name,
                model=self.model,
            )
        return TTSHealth(
            available=bool(body.get("available")),
            detail=str(body.get("detail", "Sesame service reported no detail")),
            provider=self.provider_name,
            model=str(body.get("model", self.model)),
        )

    async def synthesize(self, text: str, *, language: str | None = None) -> TTSSynthesisResult:
        health = await self.check_health()
        if not health.available:
            raise TTSServiceError(f"Speech generation unavailable: {health.detail}")
        if not text.strip() or len(text) > 1000:
            raise TTSServiceError("text must be 1-1000 characters")
        try:
            client = await self._get_client()
            response = await client.post(
                f"{self._base_url}/synthesize",
                json={"text": text.strip()},
                headers=self._headers(),
            )
        except httpx.HTTPError as exc:
            raise TTSServiceError(f"Sesame service request failed: {type(exc).__name__}") from exc
        if response.status_code != 200:
            raise TTSServiceError(
                f"Sesame service returned HTTP {response.status_code}: "
                f"{response.text[:200]}"
            )
        audio = response.content
        if len(audio) < 12 or audio[:4] != b"RIFF" or audio[8:12] != b"WAVE":
            raise TTSServiceError("Sesame service did not return a WAV payload")
        return TTSSynthesisResult(
            audio=audio,
            content_type="audio/wav",
            provider=self.provider_name,
            model=health.model or self.model,
        )

    async def aclose(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None
