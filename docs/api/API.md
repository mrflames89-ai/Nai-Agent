# NAI — API Documentation

Base URL: `http://127.0.0.1:8000`

Authentication uses an HTTP-only session cookie set by `POST /api/v1/auth/login`. Registration and login also return the opaque token as `access_token` so a separate-origin browser client can send `Authorization: Bearer <token>`. Session tokens are hashed in the database and can be revoked with logout.

## Endpoints

### `GET /api/v1/health`

Returns application status, database status, configured AI provider, and TTS status. No authentication required.

### `GET /api/v1/health/ai`

Checks whether the configured LLM provider is reachable. `mock` always reports available.

### `POST /api/v1/auth/register`

```json
{ "email": "user@example.com", "password": "at-least-12-chars", "display_name": "User" }
```

Returns the public user object. Password requirements are enforced server-side.

### `POST /api/v1/auth/login`

```json
{ "email": "user@example.com", "password": "..." }
```

Sets the session cookie and returns the public user object.

### `POST /api/v1/auth/logout`

Revokes the current session.

### `GET /api/v1/auth/me`

Returns the authenticated user.

### `POST /api/v1/chat`

```json
{ "message": "Hello NAI", "conversation_id": null }
```

Creates or continues an owned conversation, persists both messages, and returns the assistant response with timing metadata.

### `GET /api/v1/conversations`

Lists the authenticated user's conversations, newest first.

### `GET /api/v1/conversations/{id}/messages`

Returns messages in one conversation owned by the authenticated user.

### `WS /ws/chat?token=<session_token>`

WebSocket chat stream. Client sends:

```json
{ "type": "message", "content": "Hello", "conversation_id": null }
```

Server emits `token` events, then `done` with conversation ID and timing, or `error`. The token is the same opaque value as the session cookie.

## Planned (not implemented)

- `POST /api/v1/speech/transcribe` — Whisper.cpp.
- `POST /api/v1/speech/synthesize` — internal Sesame audio endpoint with timeouts and cleanup.
- Task, memory, reminder, and device endpoints.

## Conventions

- All timestamps are UTC ISO-8601.
- Errors use `{"detail": "..."}`; internal exceptions are not exposed.
- Every user-owned resource is scoped to the authenticated user; accessing another user's ID returns 404.
