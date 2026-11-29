# NAI — Local AI Voice Assistant

NAI is a locally hosted, privacy-focused AI assistant. The long-term goal is a natural voice assistant built from independently upgradeable components: speech recognition, a local language model, conversation memory, controlled task execution, and **Sesame CSM** for speech generation.

> **Current state (2026-11-25):** Phases 0–3, 7, 8, and 9 are complete for the implemented scope: local text inference with Ollama, web chat/history/settings/status, local English speech recognition with whisper.cpp, per-user memory/retention controls, explicit allow-listed task execution, and role/session controls are verified. Sesame speech generation, the complete audible voice loop, automatic LLM-driven tool planning, Nigerian-language acceptance (a local smoke failed accuracy and latency), and device integration are **not** operational. Phase 6 wake word has discovery, fail-closed interfaces, and blocker evidence only — no activation or false-alarm result is claimed. Do not treat UI placeholders as completed features.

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

## Quick start (local deployment)

Prerequisites: `.venv` with backend dependencies, `frontend/node_modules`, Ollama
running with `qwen3:4b` pulled, and optional whisper.cpp runtime/models. Then:

```powershell
.\scripts\start_local.cmd
```

Open `http://127.0.0.1:3000` and register an account. The launcher starts the
backend on `127.0.0.1:8000` with `NAI_AI_PROVIDER=ollama` and
`NAI_STT_PROVIDER=whisper_cpp`, starts the web client on `127.0.0.1:3000`, starts
only services that are not already listening, and prints live health. Logs and
PID files are written to the git-ignored `logs/` directory. Use
`.\scripts\start_local.cmd -Status` to check and `-Stop` to stop services started
by the launcher. The `.cmd` wrapper avoids changing the system execution policy.

See [`docs/development/SETUP.md`](docs/development/SETUP.md) for manual setup.

```powershell
# Manual setup from scratch
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
Copy-Item .env.example .env
.\scripts\setup_whisper.ps1
cd frontend
npm.cmd install
cd ..
.\scripts\start_local.cmd
```

`mock` providers are for automated tests only and are never enabled by the
launcher; production rejects them. Keep Ollama and whisper.cpp server-side and
loopback-only. If the Status page shows `Speech recognition: unavailable`, the
host may be blocking the unsigned whisper.cpp DLL; text chat and the other
completed phases still work, and no speech recognition capability is claimed in
that state.

A bounded real-provider load probe is available after the launcher is running:

```powershell
.\.venv\Scripts\python.exe scripts/live_load_check.py
```

It refuses to run unless the backend confirms `ollama` and Ollama confirms the exact model tag, then sends six authenticated chats at concurrency three and records latency plus psutil CPU/RAM in `reports/live_load_check.json`. It is a CPU-bound smoke measurement, not an SLA. See `TEST_REPORT.md`.

The browser records microphone audio with MediaRecorder, decodes and resamples it to 16 kHz mono WAV, and posts it to `POST /api/v1/speech/transcribe`. Uploads are authenticated and limited to 16-bit PCM WAV, 30 seconds, and 12 MB. Raw audio is never persisted; only metadata is audited. The embedded verification browser denied OS microphone permission, so that flow was verified with a synthetic local speech stream through the real recording pipeline.

Phase 7 adds authenticated per-user settings and memory endpoints with retention controls. Users can disable memory writes, set a retention window, add/edit/delete entries, purge expired entries, and clear all their own memories. Every query is ownership-scoped; audit records contain IDs, types, counts, and changed field names, never memory content. See `docs/api/API.md` and `reports/browser_phase7.json`.

Phase 8 adds an explicit task allow-list at `/tasks`: `clock`, `calculate`, `conversation.summary`, `reminder.create`, and `note.create`. Read-only tools complete immediately; mutating tools are staged and do not change anything until a separate confirmation is submitted. There is no shell, arbitrary Python, unrestricted database access, or automatic LLM-driven tool execution. Arithmetic uses a bounded AST evaluator rather than `eval`, pending confirmations are bounded per user, and task audits remain metadata-only. See `nai-runtime/task_engine/README.md`, `docs/api/API.md`, and `reports/browser_phase8.json`.

Phase 9 adds server-side administrator bootstrap, a role-gated `/admin` page, and session management in `/settings`. Administrators can view and change other users' role/access state but cannot modify their own account there; users can revoke other sessions but not the current one. See `docs/api/API.md`, `docs/security/SECURITY.md`, and `reports/browser_phase9.json`.

## Phase 4 — Sesame CSM deployment infrastructure

Sesame speech generation is still **BLOCKED on the development host** (no CUDA GPU, Python 3.15, no HF token/weights). The infrastructure for a CUDA laptop is in place: `scripts/setup_sesame.ps1` creates an isolated Python 3.10 environment, `scripts/evaluate_sesame.py` produces real local audio evidence, `scripts/start_sesame.cmd` runs a loopback-only service, and `POST /api/v1/tts/synthesize` is the authenticated backend endpoint. Generation is fail-closed until the evidence gate passes. See [`docs/sesame/SESAME_DEPLOYMENT.md`](docs/sesame/SESAME_DEPLOYMENT.md). No audio, weights, tokens, or raw recordings are committed.

## Phase 11 — Nigerian languages

Phase 11 is discovery-first: existing models are evaluated before any training or download. The registry, comparison, evaluation framework, and management design are in [`MODEL_REGISTRY.md`](MODEL_REGISTRY.md) and [`docs/models/`](docs/models/).

- NaijaVox-2.0 (Apache-2.0, pinned revision `22b94de94e59419cc9d6e25e6eaeceb1f1c42d00`) is the first candidate covering Nigerian English, Pidgin, Yoruba, Hausa, and Igbo. Its published WERs are self-reported and are not local results. The local 10-sample CPU smoke completed but failed acceptance (strict WER 0.7652, RTF 5.23×–17.94×); no language route was promoted.
- Model acquisition is an operator CLI action: `.\.venv\Scripts\python.exe scripts/manage_models.py status` / `plan <id>` / `install <id> --yes`. The HTTP API exposes read-only status plus admin controls; downloads are not exposed over HTTP.
- Real local evaluation runs in an isolated `.venv-nlp` pinned to `torch==2.15.0`, `transformers==4.48.3`, `protobuf==7.36.2`, and `accelerate==1.16.0`: `.\.venv-nlp\Scripts\python.exe scripts/evaluate_nigerian_asr.py --model-dir <dir> --samples-dir <dir>`. Results or blockers are written to `reports/naijavox_evaluation.json`.
- The Chat page offers an optional speech language. `auto` falls back to the configured English route with an explicit reason; manual selections are honoured but labelled unverified. There is no language identification claim.
- Qwen3 remains the LLM baseline. TTS remains isolated and non-generating; all TTS route statuses are `BLOCKED`.

## Sesame CSM

The official repository is cloned to `third_party/csm/` at commit `daed31e6d42cf71873999075de204fa37d2acec3`. It is **not** installed or verified on this machine yet. The official example has not been run. A non-generating readiness check is available with `.\.venv\Scripts\python.exe scripts\check_sesame_readiness.py`; it records six blockers in `reports/sesame_readiness.json` and never fabricates audio. Requirements, hardware limitations, and model-access findings are recorded in [`docs/sesame/SESAME_COMPATIBILITY.md`](docs/sesame/SESAME_COMPATIBILITY.md).

## Project tracking

Start with [`PROJECT_STATUS.md`](PROJECT_STATUS.md). The complete phased plan is in [`ROADMAP.md`](ROADMAP.md), with task-level detail in [`TASK_BOARD.md`](TASK_BOARD.md). Evidence and honest limitations are in [`TEST_REPORT.md`](TEST_REPORT.md).

## Licences

NAI application code is developed under the repository licence (to be selected by the team). Sesame CSM is Apache-2.0; model weights have their own terms. Whisper.cpp runtime/model terms must be reviewed before deployment. See [`MODEL_REGISTRY.md`](MODEL_REGISTRY.md) before deploying any model.
