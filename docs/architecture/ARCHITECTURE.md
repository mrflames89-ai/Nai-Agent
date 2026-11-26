# NAI — Architecture

## Goal

A local assistant composed of independently replaceable services. Text conversation is the first working vertical slice; voice and devices are added later behind interfaces.

## Current logical view

```
Browser (Next.js)
   │  HTTPS/WS
   ▼
NAI Backend Gateway (FastAPI)
   ├── Auth / sessions / role-gated admin / user isolation
   ├── Conversation + message persistence
   ├── Rate limiting / validation / audit log
   ├── Allow-listed task engine (staged confirmation)
   └── AI service abstraction
          ├── Ollama adapter  (real local inference)
          └── Mock adapter    (offline verification)
```

## Target logical view

```
Microphone / wake word
        │
        ▼
Speech-to-text (Whisper.cpp) ──► NLU / conversation context
                                      │
                                      ▼
                              Local LLM (Ollama)
                                      │
                                      ▼
                         Sesame CSM speech generation
                                      │
                                      ▼
                          Audio manager + browser playback
```

Backend and AI runtimes are separate processes. The Sesame service is internal-only and must not be exposed to the LAN. Ollama also stays bound to localhost.

## Services

| Service | Responsibility | Status |
| --- | --- | --- |
| Web client | Auth UI, chat, history, settings, status, task confirmation | Implemented for text/settings/memory/tasks; physical mic permission unverified |
| Backend gateway | Auth, roles, sessions, validation, routing, conversations, rate limits, audit | Implemented for active phases; production hardening still required |
| STT runtime | English audio → text | Verified with local whisper.cpp; physical mic capture unverified |
| LLM runtime | Text generation/streaming via Ollama | Verified with local Ollama |
| NLU/context | Intent handling and user context | Basic conversation context; no automatic tool planner |
| Sesame TTS adapter | Text → audio through isolated Sesame checkout | Non-generating; engine not verified |
| Wake word | Always-on "Hey NAI" detection | BLOCKED: fail-closed contract and status/metadata-only evaluation only; no detector, model, or audio evidence |
| Task engine | Allow-listed actions only | Implemented with explicit tools and staged confirmation |
| Audio manager | Playback/interruption lifecycle | Not started |
| Database | Users, settings, sessions, conversations, messages, reminders, tasks, memories, audit logs | Implemented for active phases |

## Data isolation

Every user-owned row carries `user_id`. All repository queries must filter by the authenticated user. Session tokens are hashed before storage; passwords are hashed with bcrypt. Raw microphone audio is not stored by default.

## Failure and security posture

- Configuration comes from environment variables; no secrets in source.
- Internal model services are not exposed to untrusted networks.
- The LLM cannot execute shell commands or arbitrary SQL. Phase 8 tools are invoked explicitly from a fixed allow-list; mutating side effects require separate confirmation, and arithmetic uses a bounded AST evaluator rather than `eval`.
- Auth endpoints have an in-process rate limit for development; production needs a shared limiter.
- Admin role is assigned only server-side; every admin endpoint rechecks the role. Explicit bearer tokens take precedence over cookies.
- Timeouts are required for all model-service calls.
- Audio generation, when implemented, must include cleanup and correlation IDs.

## Replacement points

- `backend/app/services/ai/base.py` — swap LLM providers.
- `backend/app/services/wake_word/base.py` — add a real wake-word detector without changing the gateway; it must stay fail-closed until evidence exists.
- `nai-runtime/text_to_speech/base.py` — swap TTS engines without changing the gateway.
- `backend/app/config.py` — central configuration.
- `nai-runtime/task_engine/tools.py` — change the tool allow-list and argument contracts.
- Database URL switch — SQLite in development, PostgreSQL in deployment.
