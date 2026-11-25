# NAI — API Documentation

Base URL: `http://127.0.0.1:8000`

Authentication uses an HTTP-only session cookie set by `POST /api/v1/auth/login`. Registration and login also return the opaque token as `access_token` so a separate-origin browser client can send `Authorization: Bearer <token>`. Session tokens are hashed in the database and can be revoked with logout.

## Endpoints

### `GET /api/v1/health`

Returns application status, database status, configured AI provider, TTS provider, and STT provider/model. No authentication required.

### `GET /api/v1/health/ai`

Checks whether the configured LLM provider is reachable. `mock` always reports available.

### `GET /api/v1/health/stt`

Reports the configured STT provider, selected model (for whisper.cpp, the model filename stem without `ggml-`), availability, and a short detail string. No authentication required; the real health detail on this host is `whisper.cpp version: 1.9.6`.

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

### `POST /api/v1/speech/transcribe`

Multipart form upload with field name `audio`. Requires authentication. The file must be a 16-bit PCM WAV (RIFF header and declared size are validated, not just the MIME type), at most 12 MB and 30 seconds. Requests are rate-limited per user and serialized through a one-slot queue (5-second wait limit). No raw audio is persisted; only provider/model/duration/RTF metadata is written to the audit log.

Success response:

```json
{
  "text": "What is the capital of France?",
  "provider": "whisper_cpp",
  "model": "base.en",
  "language": "en",
  "audio_duration_seconds": 2.0,
  "elapsed_ms": 1400.0,
  "real_time_factor": 0.7
}
```

Errors: `401` unauthenticated, `413` over size limit, `415` wrong content type, `422` malformed/truncated/over-duration WAV, `429` rate limit, `503` queue full or STT backend unavailable. Silence is not an error; whisper.cpp may return `You` or `[BLANK_AUDIO]`.

### `WS /ws/chat?token=<session_token>`

WebSocket chat stream. Client sends:

```json
{ "type": "message", "content": "Hello", "conversation_id": null }
```

Server emits `token` events, then `done` with conversation ID and timing, or `error`. The token is the same opaque value as the session cookie.

## Planned (not implemented)

- `POST /api/v1/speech/synthesize` — internal Sesame audio endpoint with timeouts and cleanup.
- Task, memory, reminder, and device endpoints.

## Conventions

- All timestamps are UTC ISO-8601.
- Errors use `{"detail": "..."}`; internal exceptions are not exposed.
- Every user-owned resource is scoped to the authenticated user; accessing another user's ID returns 404.
- Model runtimes remain server-side/loopback only. No external AI inference API is used.
