# NAI — Project Status

_Last updated: 2026-11-25 after Phase 7 (Memory) verification._

## Current phase

**Phase 0 — Project Foundation (COMPLETED)**

**Sprint 1 — Text-based local AI assistant (COMPLETED with mock provider)**

**Sprint 2 — Live Local AI Integration (COMPLETED — verified with real Ollama inference)**

**Phase 3 — Speech Recognition (COMPLETED — verified with local whisper.cpp and real Ollama)**

**Phase 4 — Sesame Speech Generation (BLOCKED — non-generating readiness diagnostic completed)**

**Phase 7 — Memory (COMPLETED — verified with authenticated per-user APIs, retention controls, and browser evidence)**

## Current milestone

Phase 7 memory and retention controls are implemented and accepted: authenticated settings/memory APIs, ownership-scoped CRUD, retention filtering/purge/clear, disabled-write controls, metadata-only audits, 43 passing backend/runtime tests, frontend typecheck/build, and browser verification with mock providers. No LLM inference was under test in that browser run; the mock providers are explicitly recorded in `reports/browser_phase7.json`. Speech recognition from Phase 3 remains accepted with the documented physical-microphone limitation.

## Completed

- Hardware, OS, GPU, and tool inspection recorded in `docs/environment/ENVIRONMENT.md`.
- Repository structure, environment templates, and all tracking documents created.
- Official Sesame CSM repository cloned to `third_party/csm/` at pinned commit `daed31e6d42cf71873999075de204fa37d2acec3`; README, requirements, licence, Windows/CUDA constraints, and the alternative Hugging Face Transformers path documented.
- Backend: configuration, async SQLAlchemy models for all 9 initial tables, bcrypt passwords, hashed revocable sessions, rate limiting, audit logging, health endpoints, registration/login/logout, chat persistence, conversation history, WebSocket streaming, and request correlation IDs.
- AI service abstraction with Ollama adapter and deterministic offline mock provider (tests only; production rejects mock).
- Sprint 2: Ollama adapter hardened with explicit connection, timeout, HTTP, JSON, and missing-model errors; health check requires an exact tag; measured CPU benchmark and live end-to-end check added.
- Phase 3: verified whisper.cpp b5907 runtime plus `base.en` and `small.en` models installed via `scripts/setup_whisper.ps1`; binaries/weights git-ignored.
- Phase 3: STT service contract, RIFF/WAV header + MIME + duration/size validation, whisper.cpp adapter, mock/disabled providers, factory, authenticated endpoint, health endpoint, lifecycle, queue semaphore, cleanup, and metadata-only audit records.
- Phase 3: browser recording controls, MediaRecorder → 16 kHz mono PCM WAV conversion, authenticated transcription request, editable draft, stop/cancel, and status panel with real STT provider/model.
- Phase 3: reproducible evaluation and live acceptance scripts with JSON evidence in `reports/`.
- Runtime-neutral TTS interface plus non-generating Sesame adapter with WAV/cleanup helpers and chunking.
- Frontend: Next.js/TypeScript/Tailwind app with light/dark mode, landing page, auth forms, streaming chat, history sidebar, status page, and settings page.
- Ollama v0.40.18 installed from the verified signed installer; `qwen3:4b` pulled and verified (ID `359d7dd4bcda`, 2.5 GB, Q4_K_M, Apache-2.0).
- Phase 4: non-generating readiness diagnostic (`scripts/check_sesame_readiness.py`) records six concrete blockers in `reports/sesame_readiness.json`; no dependencies, weights, example run, or audio are claimed.
- Phase 7: settings and memory APIs, per-user ownership, retention controls, metadata-only audits, and management UI; browser evidence in `reports/browser_phase7.json`.
- Tests: **43 passed, 1 warning in 7.32s**; Next.js typecheck and production build succeeded. See `TEST_REPORT.md`.

## In progress

- Reassessing Phase 8 allow-listed task execution after the Phase 7 commit; Sesame-controlled phases remain blocked.

## Pending

- Sesame standalone example run and resource measurement.
- Complete voice pipeline, wake word, controlled task execution, performance/load testing, Nigerian languages, IoT/robotics.

## Blockers

1. **SESAME-02 readiness check reports 6 blockers.** No CUDA GPU, Python 3.15 vs recommended 3.10, no HF token/weights, no isolated Sesame environment, and no ffmpeg. No CUDA host: Sesame CSM officially requires a CUDA-compatible GPU; this machine has Intel integrated graphics only.
2. **Python 3.15 only.** Sesame pins older PyTorch/transformers and recommends Python 3.10. Compatibility is unverified.
3. **Hugging Face access not configured.** Weight availability for `sesame/csm-1b` was not tested; `meta-llama/Llama-3.2-1B` is gated.
4. **Embedded-browser microphone permission denied.** `getUserMedia({audio:true})` returned `NotAllowedError: Permission denied`; no permission-grant tool is available. The recording pipeline was verified with a synthetic local speech stream, not a physical mic.
5. **Accent coverage unavailable.** Only `Microsoft David Desktop` and `Microsoft Zira Desktop`, both en-US, are installed for fixture synthesis.
6. **Docker unavailable.** `docker-compose.yml` and Dockerfile are templates, not verified on this host.

## Latest working build

- Backend/runtime tests: `.\.venv\Scripts\python.exe -m pytest backend/tests nai-runtime/text_to_speech/tests -q` → **43 passed, 1 warning**.
- Live backend checks: `scripts/live_integration_check.py` → **12/12 passed** with `NAI_AI_PROVIDER=ollama`.
- Live STT checks: `scripts/live_stt_check.py` → **11/11 passed** with `NAI_STT_PROVIDER=whisper_cpp`.
- STT evaluation: `scripts/evaluate_stt.py --model base.en --model small.en` → base.en WER 8.1% / RTF 0.592; small.en WER 8.94% / RTF 2.352.
- Frontend: `npm.cmd run typecheck` clean; `npm.cmd run build` succeeded with 9 static pages.
- Browser flow against the live backend: status panel shows `whisper_cpp/base.en`; registration; real transcription; editable draft; streamed Ollama answer `Paris`; manual stop/cancel; no console errors.
- Phase 7 browser flow: settings retention save, memory create/inline-edit/delete, disabled-memory controls, purge, clear, unauthenticated 401, and second-user isolation.
- Text chat and speech recognition respond end-to-end through real local providers; voice generation is intentionally disabled.

## Next milestone

Reassess and implement Phase 8 allow-listed task execution, then keep Sesame CSM compatibility (SESAME-02/03) and the complete voice pipeline blocked until real audio generation is verified. Phase 3 was not accepted on mock STT evidence; no speech generation claim is made.
