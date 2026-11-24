# NAI — Changelog

## 2026-11-24

### Sprint 2 — Live Local AI Integration (completed)

#### Added

- Windows Ollama installation/verification guide at `docs/development/OLLAMA.md`.
- `scripts/benchmark_ollama.py` for measured local inference benchmarking (TTFT, total time, tokens/s, RAM, CPU, GPU where available).
- `scripts/live_integration_check.py` for live backend + Ollama end-to-end checks.
- Explicit Ollama adapter handling for connection failures, timeouts, HTTP/JSON errors, and missing-model errors.
- Adapter tests for missing models, connection refusal, and timeouts; `psutil` dependency for resource sampling.
- Sprint 2 Sesame findings: native Hugging Face Transformers path and Apache-2.0 model card recorded in `docs/sesame/SESAME_COMPATIBILITY.md`.
- Verified Ollama v0.40.18 installation and `qwen3:4b` model pull; model metadata recorded in `MODEL_REGISTRY.md`.
- `NAI_OLLAMA_MAX_TOKENS` generation cap so thinking-capable models cannot occupy the CPU indefinitely.
- Benchmark records Qwen3 thinking characters separately from visible answer text.

#### Changed

- Ollama health check now requires an exact model tag when a tag is configured, avoiding false positives from unrelated tags of the same family.
- `docs/development/SETUP.md` now links to the dedicated Ollama guide.
- Benchmark caps raised to 512/512/1024 after discovering that smaller caps let Qwen3 reasoning consume the entire budget and leave an empty visible answer.
- Live check HTTP timeout raised from 300s to 900s for CPU-only inference; anonymous check now clears stale session cookies.
- Benchmark `/api/show` now uses POST, matching the Ollama API.

#### Verified

- Backend/runtime tests: **22 passed, 1 warning in 3.50s**.
- Live backend acceptance with `NAI_AI_PROVIDER=ollama`: **12/12 checks passed**.
- Measured `qwen3:4b` CPU inference: 8.57–8.68 tokens/s across three scenarios; see `TEST_REPORT.md`.
- Browser flow with the real provider: registration, streamed chat, history after reload, `/status` showing `ollama` / `qwen3:4b`, invalid-message handling, no console errors.
- Final `npm.cmd run build` → 9 static pages generated; backend/runtime tests remain 22 passed.

### Initial foundation (2026-11-24)

#### Added

- Initial repository structure and project tracking documents.
- Environment report at `docs/environment/ENVIRONMENT.md`.
- Official Sesame CSM repository checkout at `third_party/csm/`, pinned to commit `daed31e6d42cf71873999075de204fa37d2acec3`, with compatibility findings in `docs/sesame/SESAME_COMPATIBILITY.md`.
- `.env.example` and `frontend/.env.example` covering backend, database, provider, and future Sesame settings.
- Backend gateway: async SQLAlchemy models (9 initial tables), bcrypt password hashing, hashed revocable sessions, rate limiting, audit logging, health endpoints, auth endpoints, text chat, conversation history, WebSocket streaming, and request correlation IDs.
- AI service abstraction with an Ollama adapter and a deterministic offline mock provider.
- Runtime-neutral TTS contract plus a non-generating Sesame adapter with WAV validation, cleanup-safe temporary files, and text chunking.
- Next.js/TypeScript/Tailwind client with light/dark mode, auth, streaming chat, history sidebar, status and settings pages, and disabled voice placeholders.
- Docker/PostgreSQL deployment template and environment-check script.

### Changed

- WebSocket chat accepts `content` from clients and maps it to the shared `message` schema.
- `SesameConfig.from_env()` uses instance defaults so slots dataclasses work correctly.

### Verified

- Backend/runtime tests: 17 passed (`TEST_REPORT.md`).
- Frontend production build succeeded with Next.js 15.5.29.

### Known limitations (current)

- Real local LLM inference is verified on CPU only; GPU acceleration was unavailable on this host.
- Sesame CSM official example has not been run; no audio generation is claimed.
- Docker is unavailable, so container configuration is unverified.
