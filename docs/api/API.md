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

### `GET /api/v1/settings`

Returns the authenticated user's settings. Defaults are created on first use in a concurrency-safe way.

```json
{
  "theme": "system",
  "preferred_voice": null,
  "memory_enabled": true,
  "microphone_enabled": false,
  "audio_storage_enabled": false,
  "retention_days": 30
}
```

`audio_storage_enabled` is always `false`; raw audio storage is not implemented.

### `PATCH /api/v1/settings`

Accepts one or more of `theme` (`system`, `light`, `dark`), `memory_enabled` (boolean), and `retention_days` (1–3650). Unknown fields, null values, empty bodies, and out-of-range values return 422. Returns the updated settings with 200. Unauthenticated requests return 401.

Disabling memory blocks memory create/update with 403 but leaves read, delete, purge, and clear available so users can remove stored data.

### `GET /api/v1/memories`

Returns the authenticated user's visible memories, newest first, capped at 200 entries. Entries older than `retention_days` are hidden. Returns 401 when unauthenticated.

```json
[
  {
    "id": "…",
    "memory_type": "note",
    "content": "…",
    "source_message_id": null,
    "created_at": "2026-11-25T00:00:00Z"
  }
]
```

### `POST /api/v1/memories`

Creates a memory with 201. Body:

```json
{
  "content": "User prefers concise answers",
  "memory_type": "preference",
  "source_message_id": null
}
```

`memory_type` must be `fact`, `preference`, `instruction`, or `note`; `content` is trimmed and limited to 8000 characters. An optional `source_message_id` must reference a message owned by the same user or the request returns 404. Blank content, unknown types, empty updates, and extra fields return 422; disabled memory writes return 403.

### `GET /api/v1/memories/{id}`

Returns one owned, non-expired memory with 200. Unknown or other users' IDs return 404.

### `PATCH /api/v1/memories/{id}`

Updates one or more of `content`, `memory_type`, and `source_message_id`; returns 200 with the updated memory. Empty/null-only bodies, invalid types, blank content, and extra fields return 422. Disabled memory writes return 403; unknown or other users' IDs return 404.

### `DELETE /api/v1/memories/{id}`

Deletes one owned memory and returns 204. Deletion remains available while memory writes are disabled. Unknown or other users' IDs return 404.

### `POST /api/v1/memories/purge`

Deletes all owned memories outside the user's retention window. Returns 200:

```json
{ "deleted": 0, "retention_days": 30 }
```

### `POST /api/v1/memories/clear`

Deletes all owned memories regardless of age. Returns 200 with `{ "deleted": <count> }`.

All settings and memory audit records contain only IDs, types, counts, retention days, and changed field names; memory content is never audited.

### `WS /ws/chat?token=<session_token>`

WebSocket chat stream. Client sends:

```json
{ "type": "message", "content": "Hello", "conversation_id": null }
```

Server emits `token` events, then `done` with conversation ID and timing, or `error`. The token is the same opaque value as the session cookie.

## Planned (not implemented)

- `POST /api/v1/speech/synthesize` — internal Sesame audio endpoint with timeouts and cleanup.
- Task, reminder, and device endpoints.

## Conventions

- All timestamps are UTC ISO-8601.
- Errors use `{"detail": "..."}`; internal exceptions are not exposed.
- Every user-owned resource is scoped to the authenticated user; accessing another user's ID returns 404.
- Model runtimes remain server-side/loopback only. No external AI inference API is used.
