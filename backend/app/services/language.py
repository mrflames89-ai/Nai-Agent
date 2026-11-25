"""Language catalogue, routing, and honest capability markers (Phase 11).

No language identifier is claimed here. Automatic selection is only permitted
when a route has been locally verified; otherwise the configured English route
is used and the reason is returned to the caller. Diacritics are preserved
byte-for-byte: no transliteration, lower-casing, or Unicode folding is applied
to transcripts or user text.
"""

from __future__ import annotations

import json
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass

IMPLEMENTED = "IMPLEMENTED"
TESTED = "TESTED"
VERIFIED = "VERIFIED"
EXPERIMENTAL = "EXPERIMENTAL"
BLOCKED = "BLOCKED"

SUPPORTED = ("en", "pcm", "yo", "ha", "ig")

_LANGUAGE_NAMES = {
    "en": ("English", "Nigerian English"),
    "pcm": ("Nigerian Pidgin", "Pidgin"),
    "yo": ("Yoruba",),
    "ha": ("Hausa",),
    "ig": ("Igbo",),
}

# Statuses describe verified *routes in NAI*, not model-card claims.
# They are deliberately conservative and are updated only with real evidence.
_ROUTE_STATUS: dict[str, dict[str, str]] = {
    "en": {
        "asr": VERIFIED,
        "llm": VERIFIED,
        "tts": BLOCKED,
        "lid": BLOCKED,
    },
    "pcm": {
        "asr": EXPERIMENTAL,
        "llm": EXPERIMENTAL,
        "tts": BLOCKED,
        "lid": BLOCKED,
    },
    "yo": {
        "asr": EXPERIMENTAL,
        "llm": EXPERIMENTAL,
        "tts": BLOCKED,
        "lid": BLOCKED,
    },
    "ha": {
        "asr": EXPERIMENTAL,
        "llm": EXPERIMENTAL,
        "tts": BLOCKED,
        "lid": BLOCKED,
    },
    "ig": {
        "asr": EXPERIMENTAL,
        "llm": EXPERIMENTAL,
        "tts": BLOCKED,
        "lid": BLOCKED,
    },
}


class LanguageError(ValueError):
    """An unsupported or malformed language selection."""


@dataclass(frozen=True, slots=True)
class LanguageInfo:
    code: str
    name: str
    aliases: tuple[str, ...]
    asr_status: str
    llm_status: str
    tts_status: str
    lid_status: str

    def as_dict(self) -> dict[str, object]:
        return {
            "code": self.code,
            "name": self.name,
            "aliases": list(self.aliases),
            "asr_status": self.asr_status,
            "llm_status": self.llm_status,
            "tts_status": self.tts_status,
            "lid_status": self.lid_status,
        }


@dataclass(frozen=True, slots=True)
class ASRRoute:
    language: str
    source: str
    verified: bool
    fallback_reason: str | None = None

    def as_dict(self) -> dict[str, object]:
        return {
            "language": self.language,
            "source": self.source,
            "verified": self.verified,
            "fallback_reason": self.fallback_reason,
        }


def language_catalog() -> list[LanguageInfo]:
    result: list[LanguageInfo] = []
    for code in SUPPORTED:
        names = _LANGUAGE_NAMES[code]
        statuses = _ROUTE_STATUS[code]
        result.append(
            LanguageInfo(
                code=code,
                name=names[0],
                aliases=names,
                asr_status=statuses["asr"],
                llm_status=statuses["llm"],
                tts_status=statuses["tts"],
                lid_status=statuses["lid"],
            )
        )
    return result


def normalise_language(value: str | None, *, allow_auto: bool = False) -> str | None:
    if value is None:
        return None
    candidate = value.strip().lower().replace("_", "-")
    if candidate in {"auto", "und"}:
        if allow_auto:
            return "auto"
        raise LanguageError("Automatic language identification is not available as a selection")
    base = candidate.split("-", 1)[0]
    for code in SUPPORTED:
        if base == code or any(base == alias.lower() for alias in _LANGUAGE_NAMES[code]):
            return code
    raise LanguageError(f"Unsupported language: {value}")


def resolve_asr_route(
    requested: str | None,
    *,
    configured: str,
    verified_languages: frozenset[str] = frozenset({"en"}),
) -> ASRRoute:
    """Honour explicit selections; fall back only for unverified 'auto'."""

    configured_code = normalise_language(configured, allow_auto=True) or "en"
    if configured_code == "auto":
        configured_code = "en"
    if requested is None or not str(requested).strip():
        return ASRRoute(configured_code, "configured", configured_code in verified_languages)
    code = normalise_language(requested, allow_auto=True)
    if code == "auto":
        if configured_code in verified_languages:
            return ASRRoute(
                configured_code,
                "automatic-unavailable",
                True,
                "Automatic language identification is not verified; using the configured route.",
            )
        return ASRRoute(
            "en",
            "automatic-unavailable",
            True,
            "No verified automatic identifier is available; using the English baseline.",
        )
    assert code is not None
    return ASRRoute(code, "manual", code in verified_languages)


def parse_language_model_map(raw: str) -> dict[str, str]:
    """Parse NAI_LLM_MODELS_BY_LANGUAGE without executing or importing anything."""

    if not raw.strip():
        return {}
    try:
        body = json.loads(raw)
    except ValueError as exc:
        raise LanguageError("NAI_LLM_MODELS_BY_LANGUAGE must be valid JSON") from exc
    if not isinstance(body, dict):
        raise LanguageError("NAI_LLM_MODELS_BY_LANGUAGE must be a JSON object")
    result: dict[str, str] = {}
    for key, value in body.items():
        if not isinstance(key, str) or not isinstance(value, str):
            raise LanguageError("Language-to-model entries must be strings")
        code = normalise_language(key)
        if code is None:
            raise LanguageError(f"Unsupported language key: {key}")
        if not value.strip() or len(value) > 128:
            raise LanguageError("Model names must be between 1 and 128 characters")
        result[code] = value.strip()
    return result


def resolve_llm_model(
    language: str | None,
    *,
    mapping: Mapping[str, str],
    default_model: str,
) -> str:
    code = normalise_language(language) if language else None
    return mapping.get(code, default_model) if code else default_model


def has_diacritics(text: str) -> bool:
    """True when the text contains combining marks or non-ASCII Latin letters."""

    return any(
        unicodedata.category(char).startswith("M") or (char.isalpha() and ord(char) > 127)
        for char in text
    )


def analyse_text(text: str) -> dict[str, object]:
    """Metadata only. This is a heuristic, not a language identification result."""

    lower = text.lower()
    markers = {
        "en": (" the ", " is ", " thank you"),
        "pcm": (" di ", " dey ", " no be ", " una ", " abeg "),
        "yo": (" àwọn ", " ní ", " àti ", " bẹ̀rẹ̀"),
        "ha": (" da ", " ne ", " cewa ", " ƙ"),
        "ig": (" na-adị ", " nke ", " ị ", " ndị "),
    }
    padded = f" {lower} "
    present = [code for code, words in markers.items() if any(word in padded for word in words)]
    return {
        "diacritics_present": has_diacritics(text),
        "code_switch_suspected": len(present) > 1,
        "heuristic_markers": present,
        "language_identified": None,
        "lid_status": BLOCKED,
        "normalisation": "none; diacritics preserved",
    }
