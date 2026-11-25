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

## Controls still required before production

- Replace in-memory rate limiting with a shared store (e.g. Redis) and add per-user limits.
- PostgreSQL hardening, backup encryption, and retention enforcement.
- Formal dependency vulnerability scanning.
- Strict session rotation and CSRF strategy for cookie-authenticated state changes.
- Prompt-injection testing and explicit tool allow-listing before Phase 8.
- Device authentication, authorization, and emergency stop before Phase 12.
- Consent verification for any voice adaptation/cloning.
- User-visible microphone permission and memory-retention controls for future voice-adaptation features; raw-audio non-storage is implemented for Phase 3 STT but must be re-reviewed before any voice cloning.

## Explicit prohibitions

- No unrestricted LLM shell commands or arbitrary database operations.
- No external AI inference API in the core text pipeline.
- No direct LAN exposure of Ollama or Sesame internal services.
- No secrets in source control.
