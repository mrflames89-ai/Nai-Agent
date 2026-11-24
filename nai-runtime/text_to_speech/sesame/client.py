"""Transport client placeholder for the future internal Sesame service.

The wire format is deliberately NOT invented here. SESAME-03 must first run the
official example and identify the supported generation API; only then should
this client be implemented against verified behaviour.
"""

from __future__ import annotations

from .configuration import SesameConfig
from .exceptions import SesameNotVerifiedError


class SesameClient:
    def __init__(self, config: SesameConfig | None = None) -> None:
        self.config = config or SesameConfig.from_env()
        self.config.validate()

    async def synthesize(self, text: str, *, request_id: str | None = None) -> bytes:
        raise SesameNotVerifiedError(
            "Sesame speech generation is unavailable: the official example has "
            "not passed SESAME-03. No audio has been generated or verified."
        )

    async def ping(self) -> bool:
        return False
