# NAI — Architecture

## Goal

A local assistant composed of independently replaceable services. Text conversation is the first working vertical slice; voice and devices are added later behind interfaces.

## Current logical view

```
Browser (Next.js)
   │  HTTPS/WS
   ▼
NAI Backend Gateway (FastAPI)
   ├── Auth / sessions / user isolation
   ├── Conversation + message persistence
   ├── Rate limiting / validation / audit log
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
| Web client | Auth UI, chat, history, settings, status | Foundation in progress |
| Backend gateway | Auth, validation, routing, conversations, rate limits, audit | In progress |
| STT runtime | English audio → text | Not started |
| LLM runtime | Text generation/streaming via Ollama | Adapter in progress |
| NLU/context | Intent handling and user context | Basic conversation context in progress |
| Sesame TTS adapter | Text → audio through isolated Sesame checkout | Interface reserved; engine not verified |
| Wake word | Always-on "Hey NAI" detection | Not started |
| Task engine | Allow-listed actions only | Not started |
| Audio manager | Playback/interruption lifecycle | Not started |
| Database | Users, settings, sessions, conversations, messages, reminders, tasks, memories, audit logs | Models in progress |

## Data isolation

Every user-owned row carries `user_id`. All repository queries must filter by the authenticated user. Session tokens are hashed before storage; passwords are hashed with bcrypt. Raw microphone audio is not stored by default.

## Failure and security posture

- Configuration comes from environment variables; no secrets in source.
- Internal model services are not exposed to untrusted networks.
- The LLM cannot execute shell commands or arbitrary SQL.
- Auth endpoints have an in-process rate limit for development; production needs a shared limiter.
- Timeouts are required for all model-service calls.
- Audio generation, when implemented, must include cleanup and correlation IDs.

## Replacement points

- `backend/app/services/ai/base.py` — swap LLM providers.
- `nai-runtime/text_to_speech/base.py` — swap TTS engines without changing the gateway.
- `backend/app/config.py` — central configuration.
- Database URL switch — SQLite in development, PostgreSQL in deployment.
