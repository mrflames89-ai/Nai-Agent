# NAI — Changelog

## 2026-11-24

### Added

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

### Known limitations

- Ollama is not installed; real local LLM inference is unverified.
- Sesame CSM official example has not been run; no audio generation is claimed.
- Docker is unavailable, so container configuration is unverified.
