# NAI — Project Status

_Last updated: 2026-11-24 during Sprint 2 (Live Local AI Integration)._

## Current phase

**Phase 0 — Project Foundation (COMPLETED)**

**Sprint 1 — Text-based local AI assistant (COMPLETED with mock provider)**

**Sprint 2 — Live Local AI Integration (COMPLETED — verified with real Ollama inference)**

## Current milestone

Replace the mock provider with verified local inference from Ollama + `qwen3:4b`. This is complete: real inference, 12/12 live backend checks, measured CPU benchmark, browser verification against the live backend, final tests, and production build all passed.

## Completed

- Hardware, OS, GPU, and tool inspection recorded in `docs/environment/ENVIRONMENT.md`.
- Repository structure, environment templates, and all tracking documents created.
- Official Sesame CSM repository cloned to `third_party/csm/` at pinned commit `daed31e6d42cf71873999075de204fa37d2acec3`; README, requirements, licence, Windows/CUDA constraints, and the alternative Hugging Face Transformers path documented.
- Backend: configuration, async SQLAlchemy models for all 9 initial tables, bcrypt passwords, hashed revocable sessions, rate limiting, audit logging, health endpoints, registration/login/logout, chat persistence, conversation history, WebSocket streaming, request correlation IDs.
- AI service abstraction with Ollama adapter and deterministic offline mock provider.
- Sprint 2: Ollama adapter hardened with explicit connection, timeout, HTTP, JSON, and missing-model errors; health check requires an exact tag; adapter tests expanded.
- Sprint 2: standalone benchmark script (`scripts/benchmark_ollama.py`), live end-to-end check (`scripts/live_integration_check.py`), and Windows installation guide (`docs/development/OLLAMA.md`) added.
- Runtime-neutral TTS interface plus non-generating Sesame adapter with WAV/cleanup helpers and chunking.
- Frontend: Next.js/TypeScript/Tailwind app with light/dark mode, landing page, auth forms, streaming chat, history sidebar, status page, settings page, and explicitly disabled voice controls.
- Ollama v0.40.18 installed from the verified signed installer; `qwen3:4b` pulled and verified (ID `359d7dd4bcda`, 2.5 GB, Q4_K_M, Apache-2.0).
- Tests: **22 passed, 1 warning in 3.50s**; Next.js production build succeeded. See `TEST_REPORT.md`.

## In progress

- None blocking Sprint 2.

## Pending

- Sesame standalone example run and resource measurement.
- Speech recognition, complete voice pipeline, wake word, memory, controlled task execution, performance/load testing, Nigerian languages, IoT/robotics.

## Blockers

1. **No CUDA GPU.** Sesame CSM officially requires a CUDA-compatible GPU; this machine has Intel integrated graphics only.
2. **Python 3.15 only.** Sesame pins older PyTorch/transformers and recommends Python 3.10. Compatibility is unverified.
3. **Hugging Face access not configured.** Weight availability for `sesame/csm-1b` was not tested; `meta-llama/Llama-3.2-1B` is gated.
4. **Low free RAM at inspection (~1.5 GB).** LLM + TTS concurrency needs measurement.
5. **Docker unavailable.** `docker-compose.yml` and Dockerfile are templates, not verified on this host.

## Latest working build

- Backend/runtime tests: `.\.venv\Scripts\python.exe -m pytest backend/tests nai-runtime/text_to_speech/tests -q` → **22 passed, 1 warning**.
- Live backend checks: `scripts/live_integration_check.py` → **12/12 passed** with `NAI_AI_PROVIDER=ollama`.
- Measured benchmark: `scripts/benchmark_ollama.py` → completed, ~8.6 tokens/s on CPU; see `TEST_REPORT.md`.
- Frontend: `npm.cmd run build` → succeeded, 9 static pages generated (Next.js 15.5.29, re-verified after Sprint 2 changes).
- Browser flow against the live backend: registration, streamed chat, history after reload, status page showing `ollama` / `qwen3:4b`, invalid-message handling, no console errors.
- Text chat responds end-to-end through the real Ollama provider; voice generation is intentionally disabled.

## Next milestone

Sesame CSM compatibility on suitable CUDA hardware (SESAME-02/03), followed by the voice pipeline. Sprint 2 was not accepted on mock-provider evidence alone.
