# NAI — Local AI Voice Assistant

NAI is a locally hosted, privacy-focused AI assistant. The long-term goal is a natural voice assistant built from independently upgradeable components: speech recognition, a local language model, conversation memory, controlled task execution, and **Sesame CSM** for speech generation.

> **Current state:** Phase 0 (foundation) and Sprint 1 (text-based local assistant) are under active development. Voice input, Sesame speech generation, wake word, memory, and device integration are **not** operational yet. Do not treat UI placeholders as completed features.

## Design principles

1. Local inference first. No external AI inference API is required for the text pipeline.
2. Modular services with explicit interfaces. A component can be replaced without rewriting the system.
3. Multi-user from the start: authentication, ownership, and user isolation are part of the foundation.
4. No fabricated test results or premature "production ready" claims.
5. Third-party code is isolated under `third_party/` and pinned to a documented commit.

## Repository map

| Path | Purpose |
| --- | --- |
| `frontend/` | Next.js + TypeScript web client |
| `backend/` | FastAPI gateway, authentication, conversations, API |
| `nai-runtime/` | Interfaces and adapters for model runtimes (STT, LLM, TTS, wake word, tasks, audio, queue) |
| `third_party/csm/` | Unmodified checkout of the official Sesame CSM repository |
| `integrations/` | Reserved for future MQTT/ESP32/device/robotics work |
| `database/` | Schema and migration records |
| `docs/` | Architecture, setup, security, API, and Sesame compatibility notes |
| `tests/` | Cross-cutting test suites |

## Quick start (development)

See [`docs/development/SETUP.md`](docs/development/SETUP.md) for full instructions.

```powershell
# 1. Python environment and backend dependencies
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
Copy-Item .env.example .env

# 2. Text assistant with the deterministic local test provider (no Ollama needed)
$env:NAI_AI_PROVIDER = "mock"
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --app-dir . --reload --port 8000

# 3. Web client
cd frontend
npm.cmd install
npm.cmd run dev
```

For real local generation, install Ollama, pull `qwen3:4b`, and set `NAI_AI_PROVIDER=ollama`. See the setup guide.

## Sesame CSM

The official repository is cloned to `third_party/csm/` at commit `daed31e6d42cf71873999075de204fa37d2acec3`. It is **not** installed or verified on this machine yet. The official example has not been run. Requirements, hardware limitations, and model-access findings are recorded in [`docs/sesame/SESAME_COMPATIBILITY.md`](docs/sesame/SESAME_COMPATIBILITY.md).

## Project tracking

Start with [`PROJECT_STATUS.md`](PROJECT_STATUS.md). The complete phased plan is in [`ROADMAP.md`](ROADMAP.md), with task-level detail in [`TASK_BOARD.md`](TASK_BOARD.md).

## Licences

NAI application code is developed under the repository licence (to be selected by the team). Sesame CSM is Apache-2.0; model weights have their own terms. See [`MODEL_REGISTRY.md`](MODEL_REGISTRY.md) before deploying any model.
