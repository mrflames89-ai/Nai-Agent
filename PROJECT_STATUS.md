# NAI — Project Status

_Last updated: 2026-11-24 after first verification run._

## Current phase

**Phase 0 — Project Foundation (COMPLETED)**

**Sprint 1 — Text-based local AI assistant (COMPLETED with mock provider; Ollama acceptance still blocked)**

## Current milestone

Verified repository with a working FastAPI gateway, authentication, persisted text conversations, WebSocket streaming, Next.js client, and an honest Sesame adapter that refuses to generate audio until the engine is verified.

## Completed

- Hardware, OS, GPU, and tool inspection recorded in `docs/environment/ENVIRONMENT.md`.
- Repository structure, environment templates, and all tracking documents created.
- Official Sesame CSM repository cloned to `third_party/csm/` at pinned commit `daed31e6d42cf71873999075de204fa37d2acec3`; README, requirements, licence, and Windows/CUDA constraints documented.
- Backend: configuration, async SQLAlchemy models for all 9 initial tables, bcrypt passwords, hashed revocable sessions, rate limiting, audit logging, health endpoints, registration/login/logout, chat persistence, conversation history, WebSocket streaming, request correlation IDs.
- AI service abstraction with Ollama adapter and deterministic offline mock provider.
- Runtime-neutral TTS interface plus non-generating Sesame adapter with WAV/cleanup helpers and chunking.
- Frontend: Next.js/TypeScript/Tailwind app with light/dark mode, landing page, auth forms, streaming chat, history sidebar, status page, settings page, and explicitly disabled voice controls.
- Tests: 17 backend/runtime tests passing; Next.js production build succeeded. See `TEST_REPORT.md`.

## In progress

- No active implementation work. Next session should begin Ollama installation/benchmark or resolve the Sesame hardware blocker.

## Pending

- Ollama installation and Qwen3 4B benchmark (blocked until installed).
- Sesame standalone example run and resource measurement.
- Speech recognition, complete voice pipeline, wake word, memory, controlled task execution, performance/load testing, Nigerian languages, IoT/robotics.

## Blockers

1. **No CUDA GPU.** Sesame CSM officially requires a CUDA-compatible GPU; this machine has Intel integrated graphics only.
2. **No Ollama installed.** Real local LLM acceptance test cannot run until Ollama is installed and `qwen3:4b` is pulled.
3. **Python 3.15 only.** Sesame pins older PyTorch/transformers and recommends Python 3.10. Compatibility is unverified.
4. **Hugging Face gated models.** No access configured for `sesame/csm-1b` and `meta-llama/Llama-3.2-1B`.
5. **Low free RAM at inspection (~1.5 GB).** LLM + TTS concurrency needs measurement.
6. **Docker unavailable.** `docker-compose.yml` and Dockerfile are templates, not verified on this host.

## Latest working build

- Backend: `.\.venv\Scripts\python.exe -m pytest backend/tests nai-runtime/text_to_speech/tests -q` → 17 passed.
- Frontend: `npm.cmd run build` → succeeded, 9 static pages generated.
- Text chat responds end-to-end through the mock provider; voice generation is intentionally disabled.

## Next milestone

Install Ollama, pull `qwen3:4b`, run the real-provider acceptance test, and record latency/RAM in `TEST_REPORT.md`. Sesame work remains blocked pending hardware/model-access decisions.
