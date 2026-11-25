# NAI — Local AI Voice Assistant

NAI is a locally hosted, privacy-focused AI assistant. The long-term goal is a natural voice assistant built from independently upgradeable components: speech recognition, a local language model, conversation memory, controlled task execution, and **Sesame CSM** for speech generation.

> **Current state (2026-11-25):** Phases 0–3, 7, and 8 are complete for the implemented scope: local text inference with Ollama, web chat/history/settings/status, local English speech recognition with whisper.cpp, per-user memory/retention controls, and explicit allow-listed task execution are verified. Sesame speech generation, the complete audible voice loop, wake word, automatic LLM-driven tool planning, Nigerian-language evaluation, and device integration are **not** operational. Do not treat UI placeholders as completed features.

## Design principles

1. Local inference first. No external AI inference API is required for the text or speech-recognition pipeline.
2. Modular services with explicit interfaces. A component can be replaced without rewriting the system.
3. Multi-user from the start: authentication, ownership, and user isolation are part of the foundation.
4. No fabricated test results or premature "production ready" claims.
5. Third-party code is isolated under `third_party/` and pinned to a documented commit.

## Repository map

| Path | Purpose |
| --- | --- |
| `frontend/` | Next.js + TypeScript web client |
| `backend/` | FastAPI gateway, authentication, conversations, STT, API |
| `nai-runtime/` | Interfaces and adapters for model runtimes (STT, LLM, TTS, wake word, tasks, audio, queue) |
| `third_party/csm/` | Unmodified checkout of the official Sesame CSM repository |
| `third_party/whispercpp/` | Git-ignored local whisper.cpp runtime and GGML models |
| `integrations/` | Reserved for future MQTT/ESP32/device/robotics work |
| `database/` | Schema and migration records |
| `docs/` | Architecture, setup, security, API, and Sesame compatibility notes |
| `fixtures/` | Tracked evaluation datasets (no raw audio) |
| `reports/` | measured JSON evidence from executed checks |
| `tests/` | Cross-cutting test suites |

## Quick start (development)

See [`docs/development/SETUP.md`](docs/development/SETUP.md) for full instructions.

```powershell
# 1. Python environment and backend dependencies
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
Copy-Item .env.example .env

# 2. Optional: install verified local whisper.cpp runtime and English models
.\scripts\setup_whisper.ps1

# 3. Text assistant with the deterministic local test provider (no Ollama needed)
$env:NAI_AI_PROVIDER = "mock"
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --app-dir . --reload --port 8000

# 4. Web client
cd frontend
npm.cmd install
npm.cmd run dev
```

For real local generation, install Ollama, pull `qwen3:4b`, and set `NAI_AI_PROVIDER=ollama`. Speech recognition defaults to `NAI_STT_PROVIDER=whisper_cpp`; `mock` is for automated tests only and `none` disables it. Production rejects both mock providers. Keep Ollama and whisper.cpp server-side/loopback only.

The browser records microphone audio with MediaRecorder, decodes and resamples it to 16 kHz mono WAV, and posts it to `POST /api/v1/speech/transcribe`. Uploads are authenticated and limited to 16-bit PCM WAV, 30 seconds, and 12 MB. Raw audio is never persisted; only metadata is audited. The embedded verification browser denied OS microphone permission, so that flow was verified with a synthetic local speech stream through the real recording pipeline.

Phase 7 adds authenticated per-user settings and memory endpoints with retention controls. Users can disable memory writes, set a retention window, add/edit/delete entries, purge expired entries, and clear all their own memories. Every query is ownership-scoped; audit records contain IDs, types, counts, and changed field names, never memory content. See `docs/api/API.md` and `reports/browser_phase7.json`.

Phase 8 adds an explicit task allow-list at `/tasks`: `clock`, `calculate`, `conversation.summary`, `reminder.create`, and `note.create`. Read-only tools complete immediately; mutating tools are staged and do not change anything until a separate confirmation is submitted. There is no shell, arbitrary Python, unrestricted database access, or automatic LLM-driven tool execution. Arithmetic uses a bounded AST evaluator rather than `eval`, pending confirmations are bounded per user, and task audits remain metadata-only. See `nai-runtime/task_engine/README.md`, `docs/api/API.md`, and `reports/browser_phase8.json`.

Phase 9 adds server-side administrator bootstrap, a role-gated `/admin` page, and session management in `/settings`. Administrators can view and change other users' role/access state but cannot modify their own account there; users can revoke other sessions but not the current one. See `docs/api/API.md`, `docs/security/SECURITY.md`, and `reports/browser_phase9.json`.

## Sesame CSM

The official repository is cloned to `third_party/csm/` at commit `daed31e6d42cf71873999075de204fa37d2acec3`. It is **not** installed or verified on this machine yet. The official example has not been run. A non-generating readiness check is available with `.\.venv\Scripts\python.exe scripts\check_sesame_readiness.py`; it records six blockers in `reports/sesame_readiness.json` and never fabricates audio. Requirements, hardware limitations, and model-access findings are recorded in [`docs/sesame/SESAME_COMPATIBILITY.md`](docs/sesame/SESAME_COMPATIBILITY.md).

## Project tracking

Start with [`PROJECT_STATUS.md`](PROJECT_STATUS.md). The complete phased plan is in [`ROADMAP.md`](ROADMAP.md), with task-level detail in [`TASK_BOARD.md`](TASK_BOARD.md). Evidence and honest limitations are in [`TEST_REPORT.md`](TEST_REPORT.md).

## Licences

NAI application code is developed under the repository licence (to be selected by the team). Sesame CSM is Apache-2.0; model weights have their own terms. Whisper.cpp runtime/model terms must be reviewed before deployment. See [`MODEL_REGISTRY.md`](MODEL_REGISTRY.md) before deploying any model.
