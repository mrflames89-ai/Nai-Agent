"""Phase 11 tests: language catalogue, routing, and honest capability markers."""

from __future__ import annotations

import pytest

from backend.app.services.language import (
    BLOCKED,
    SUPPORTED,
    LanguageError,
    analyse_text,
    language_catalog,
    normalise_language,
    parse_language_model_map,
    resolve_asr_route,
    resolve_llm_model,
)


def test_catalogue_covers_all_targets_with_blocked_lid() -> None:
    catalog = language_catalog()
    assert tuple(item.code for item in catalog) == SUPPORTED
    assert all(item.lid_status == BLOCKED for item in catalog)
    assert all(item.tts_status == BLOCKED for item in catalog)
    assert next(item for item in catalog if item.code == "en").asr_status == "VERIFIED"


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("English", "en"),
        ("NIGERIAN PIDGIN", "pcm"),
        ("Yoruba", "yo"),
        ("ha-NG", "ha"),
        ("igbo", "ig"),
        (None, None),
    ],
)
def test_normalise_language(value: str | None, expected: str | None) -> None:
    assert normalise_language(value) == expected


def test_auto_requires_explicit_opt_in() -> None:
    with pytest.raises(LanguageError):
        normalise_language("auto")
    assert normalise_language("auto", allow_auto=True) == "auto"
    with pytest.raises(LanguageError):
        normalise_language("de")


def test_auto_falls_back_to_english_baseline() -> None:
    route = resolve_asr_route("auto", configured="en")
    assert route.language == "en"
    assert route.source == "automatic-unavailable"
    assert route.verified is True
    assert "not verified" in (route.fallback_reason or "")


def test_manual_selection_is_honoured_but_unverified() -> None:
    route = resolve_asr_route("yo", configured="en")
    assert route.language == "yo"
    assert route.source == "manual"
    assert route.verified is False
    assert route.fallback_reason is None


def test_no_auto_when_configured_route_unverified() -> None:
    route = resolve_asr_route("auto", configured="pcm", verified_languages=frozenset())
    assert route.language == "en"
    assert "English baseline" in (route.fallback_reason or "")


def test_llm_map_parsing_and_routing() -> None:
    mapping = parse_language_model_map('{"yo": "qwen3:4b", "Pidgin": "custom:tag"}')
    assert mapping == {"yo": "qwen3:4b", "pcm": "custom:tag"}
    assert resolve_llm_model("yo", mapping=mapping, default_model="qwen3:4b") == "qwen3:4b"
    assert resolve_llm_model("ha", mapping=mapping, default_model="qwen3:4b") == "qwen3:4b"
    with pytest.raises(LanguageError):
        parse_language_model_map("not json")
    with pytest.raises(LanguageError):
        parse_language_model_map('{"de": "x"}')


def test_text_analysis_does_not_claim_language_id() -> None:
    result = analyse_text("The àwọn èyàn dey here")
    assert result["diacritics_present"] is True
    assert result["code_switch_suspected"] is True
    assert result["language_identified"] is None
    assert result["lid_status"] == BLOCKED
    assert "preserved" in str(result["normalisation"])
