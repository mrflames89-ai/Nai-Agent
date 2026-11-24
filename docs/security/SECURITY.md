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
- The Sesame service will be internal-only once implemented.

## Controls still required before production

- Replace in-memory rate limiting with a shared store (e.g. Redis) and add per-user limits.
- PostgreSQL hardening, backup encryption, and retention enforcement.
- Formal dependency vulnerability scanning.
- Strict session rotation and CSRF strategy for cookie-authenticated state changes.
- Prompt-injection testing and explicit tool allow-listing before Phase 8.
- Device authentication, authorization, and emergency stop before Phase 12.
- Consent verification for any voice adaptation/cloning.
- No raw microphone audio storage by default; user-visible microphone and memory controls.

## Explicit prohibitions

- No unrestricted LLM shell commands or arbitrary database operations.
- No external AI inference API in the core text pipeline.
- No direct LAN exposure of Ollama or Sesame internal services.
- No secrets in source control.
