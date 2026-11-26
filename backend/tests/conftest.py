"""Test bootstrap: isolated SQLite database and deterministic AI provider."""

from __future__ import annotations

import os
import tempfile
from collections.abc import Iterator
from pathlib import Path

import pytest

_TEST_DIR = Path(tempfile.mkdtemp(prefix="nai-backend-tests-"))
os.environ["NAI_DATABASE_URL"] = (
    "sqlite+aiosqlite:///" + (_TEST_DIR / "nai-test.db").as_posix()
)
# Model-control tests delete artefacts; never let them touch the operator store.
os.environ["NAI_MODEL_ROOT"] = str(_TEST_DIR / "models")
os.environ["NAI_AI_PROVIDER"] = "mock"
os.environ["NAI_STT_PROVIDER"] = "mock"
os.environ["NAI_WAKE_WORD_PROVIDER"] = "none"
os.environ["NAI_SECRET_KEY"] = "test-only-secret-key-1234567890"
os.environ["NAI_COOKIE_SECURE"] = "false"
os.environ["NAI_BOOTSTRAP_ADMIN_EMAILS"] = (
    "admin@example.test,admin-deactivate@example.test,phase11-admin@example.test"
)


@pytest.fixture
def client() -> Iterator:
    from fastapi.testclient import TestClient

    from backend.app.api.auth import _limiter as auth_limiter
    from backend.app.api.speech import _transcription_limiter
    from backend.app.api.wake_word import _evaluation_limiter
    from backend.app.main import app

    auth_limiter.reset()
    _transcription_limiter.reset()
    _evaluation_limiter.reset()
    with TestClient(app) as test_client:
        yield test_client
