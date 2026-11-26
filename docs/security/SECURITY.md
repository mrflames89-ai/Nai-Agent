# NAI — Security Requirements and Current Controls

## Threat model summary

NAI is a multi-user local server with access to personal conversations and, eventually, physical devices. The main risks are unauthorized access, cross-user data leakage, unsafe tool execution, model-service exposure, and unsafe voice cloning.

## Implemented controls (foundation)

- Passwords hashed with bcrypt; plaintext passwords are never stored.
- Session tokens are random, hashed at rest, revocable, and expire after a configurable TTL.
- Session cookie is HTTP-only and SameSite=Lax; `Secure` is configurable for HTTPS deployments.
- Pydantic validation on all request bodies.
- User ownership enforced by authenticated user ID on conversations and messages.
- In-process rate limit on registration/login to slow credential attacks during development.
- Audit log table for authentication and chat events.
- CORS restricted to configured origins.
- Model providers accessed through a server-side abstraction; Ollama is not exposed to the LAN by NAI.
- Speech transcription requires authentication, a per-user rate limit, and a one-slot concurrency queue with a bounded wait.
- STT uploads are restricted to 16-bit PCM WAV by MIME type, RIFF declared size, PCM format, 30-second duration, and 12 MB size.
- Raw audio is never persisted by the STT endpoint; audit records contain only provider, model, duration, RTF, user, and correlation metadata.
- whisper.cpp runs as a local server-side process; no external STT inference API is used.
- The Sesame service will be internal-only once implemented.
- Settings and memory endpoints require authentication; every memory query is filtered by the authenticated user ID.
- A cross-user `source_message_id` returns 404 rather than revealing whether another user owns a message.
- Disabling memory blocks create/update while preserving read/delete/purge/clear so users can remove stored data.
- Memory audits use an explicit metadata whitelist and a sensitive-key deny-list; content, text, tokens, passwords, transcripts, and audio are never written to audit details.
- `audio_storage_enabled` is read-only false; no raw audio retention path exists.
- Task execution uses a fixed runtime allow-list; every tool name and argument is validated before planning or execution.
- `calculate` uses a bounded AST evaluator with depth/length/magnitude limits instead of `eval`; there is no shell, arbitrary Python, or unrestricted database access path.
- Mutating tools are staged as pending records and execute only after a separate authenticated `{"confirm": true}` request; cancel and confirm clear stored payloads.
- Pending confirmations are bounded per user, task records are ownership-scoped, cross-user IDs return 404, and stored side effects are revalidated on confirmation.
- Task audits and list responses expose metadata/results only; reminder and note content is never returned from stored payloads or written to audit details.
- Administrator roles are granted only by server-side bootstrap from `NAI_BOOTSTRAP_ADMIN_EMAILS`; registration cannot send a role field.
- Every admin endpoint uses `require_admin`; direct API calls are role-gated even when navigation is hidden.
- Administrators cannot modify their own account through the admin user endpoint.
- Sessions can be listed and revoked by their owner; the current session is protected from self-revocation, and revoked tokens fail immediately.
- An explicit `Authorization: Bearer` token takes precedence over a stale session cookie.

## Phase 11 model and language controls

- Model downloads are operator CLI actions only (`scripts/manage_models.py`) and require an explicit `--yes`. There is no HTTP install endpoint.
- Only exact HTTPS URLs pinned in `backend/app/services/models/catalog.py` may be fetched; the host is restricted to `huggingface.co`. Tags and branches are rejected; every downloadable file is pinned to an immutable revision and, where available, a SHA-256.
- Size and SHA-256 are checked during streaming download and again on `verify`; failures delete partial files and set `BLOCKED`. Download ceilings and a minimum-free-space reserve are configurable via `NAI_MODEL_MAX_DOWNLOAD_BYTES` and `NAI_MODEL_MIN_FREE_BYTES`.
- Removal is restricted to `<model_root>/<id>/<revision>` with a relative-path check. No shell commands, repository hooks, or `trust_remote_code` paths exist. The runtime runner uses fixed argv and `shell=False`.
- File integrity and capability are separate: a successful download never claims model quality. `mark-verified` requires a real evaluation report on disk.
- Gated, non-commercial, and custom-licensed artefacts are marked `BLOCKED` and have no downloadable files in the catalogue.
- `/api/v1/models` is read-only for authenticated users; verify/remove/load/unload require `require_admin`. `/api/v1/languages` discloses unverified routes and fallback reasons instead of claiming language identification.
- Evaluation dependencies live in the git-ignored `.venv-nlp` environment; the backend never imports PyTorch or Transformers. Model weights, audio samples, and `data/models/state.json` are never committed.

## Phase 6 wake-word controls

- Wake word detection is disabled by default (`NAI_WAKE_WORD_PROVIDER=none`); production rejects `mock`.
- `openwakeword` is a fail-closed candidate only. It never returns a positive detection, confidence score, or false-alarm figure until a real local model and audio evaluation exist.
- Evaluation uploads require authentication, a per-user rate limit, and the same 16-bit PCM WAV validation used by STT. Audio is read in memory and never persisted.
- Wake-word audit records contain only provider, model, status, detection flag, duration, sample rate, channel count, and mock flag. No audio, transcript, or filename is written.
- The readiness diagnostic inspects configuration and imports only; it does not install packages, download weights, open a microphone, or evaluate audio.
- No pretrained English wake-word model is relabelled as `hey nai`, and the CC BY-NC-SA 4.0 pretrained-model licence is documented rather than silently adopted.
- The optional evaluator requires an exact pinned model SHA-256 and records each audio-file hash. It never downloads models, opens a microphone, persists audio, or sends audio externally; synthetic audio can only be a smoke test, not real-world acceptance.

## Controls still required before production

- Replace in-memory rate limiting with a shared store (e.g. Redis) and add per-user limits.
- PostgreSQL hardening, backup encryption, and retention enforcement.
- Formal dependency vulnerability scanning.
- Strict session rotation and CSRF strategy for cookie-authenticated state changes.
- Prompt-injection testing before enabling any future LLM-driven tool planner (Phase 8 tools currently require explicit invocation).
- Device authentication, authorization, and emergency stop before Phase 12.
- Consent verification for any voice adaptation/cloning.
- User-visible microphone permission for future voice-adaptation features; raw-audio non-storage is implemented for Phase 3 STT, and memory-retention controls are implemented for Phase 7, but both must be re-reviewed before any voice cloning.

## Explicit prohibitions

- No unrestricted LLM shell commands or arbitrary database operations.
- No external AI inference API in the core text pipeline.
- No direct LAN exposure of Ollama or Sesame internal services.
- No secrets in source control.
