# NAI — API Documentation

Base URL: `http://127.0.0.1:8000`

Authentication uses an HTTP-only session cookie set by `POST /api/v1/auth/login`. Registration and login also return the opaque token as `access_token` so a separate-origin browser client can send `Authorization: Bearer <token>`. When both are present, the explicit Bearer header takes precedence over the cookie. Session tokens are hashed in the database and can be revoked with logout or the session endpoint.

## Endpoints

### `GET /api/v1/health`

Returns application status, database status, configured AI provider, TTS provider, STT provider/model, and wake-word provider/phrase/model. The `wake_word` check is `not_implemented` by default and never reports activation evidence on mock data. No authentication required.

### `GET /api/v1/health/ai`

Checks whether the configured LLM provider is reachable. `mock` always reports available.

### `GET /api/v1/health/stt`

Reports the configured STT provider, selected model (for whisper.cpp, the model filename stem without `ggml-`), availability, and a short detail string. No authentication required; the real health detail on this host is `whisper.cpp version: 1.9.6`.

### `GET /api/v1/health/tts`

Reports the configured TTS provider (default `none`), availability, and an honest detail string. No authentication required. With `NAI_TTS_PROVIDER=none` the provider is unavailable and generation is refused. With `NAI_TTS_PROVIDER=sesame`, the backend checks the loopback Sesame service, which reports `available=true` only when CUDA and real local SESAME-03 audio evidence are present. No Nigerian-language audio is claimed by this endpoint.

### `GET /api/v1/health/wake-word`

Reports the wake-word provider, status (`DISABLED`, `BLOCKED`, `MOCK`, `TESTED`, or `VERIFIED`), availability, phrase, optional model name, and two explicit booleans: `activation_tested` and `false_alarm_rate_measured`. Both are `false` in Phase 6. No authentication required.

### `POST /api/v1/wake-word/evaluate`

Requires authentication. Accepts the `audio` multipart field with the same 16-bit PCM WAV rules as transcription (default 2 MB / 5 s, rate-limited per user). The service validates audio in memory and returns metadata only: provider, model, phrase, status, `detected=false`, `confidence=null`, duration/sample-rate/channel information, and the two evidence booleans. It does **not** run a detector in Phase 6, and raw audio is never persisted or audited. Errors: `401`, `413`, `415`, `422`, `429`.

### `GET /api/v1/languages`

Requires authentication. Returns the five-variety language catalogue with per-task status, the current ASR route, verified ASR languages, configured/default LLM model, per-language LLM overrides, and notes explaining that LID is not available. Optional `configured_language` query parameter changes the reported configured route; invalid codes return HTTP 400.

### `GET /api/v1/models`

Requires authentication. Read-only list of the model catalogue with name, provider, identifier, pinned version, task, languages, source, licence, size/RAM/GPU needs, install/verification status, limitations, and load state. No download endpoint is exposed.

### `POST /api/v1/models/{id}/verify`, `DELETE /api/v1/models/{id}`, `POST /api/v1/models/{id}/load`, `POST /api/v1/models/{id}/unload`

Require the admin role. Re-hash local files, remove local files, or run/report the isolated no-shell runtime probe. Unknown IDs return 404; invalid state returns 409. File-hash verification does not grant capability verification.

### `POST /api/v1/speech/transcribe`

Accepts the existing `audio` WAV file plus an optional `language` form field (`en`, `pcm`, `yo`, `ha`, `ig`, or `auto`). The response includes `language_source` (`configured`, `manual`, `automatic-unavailable`), `language_verified`, `fallback_reason`, `detected_language` (always null), `code_switch_suspected`, `diacritics_present`, and `normalisation`. Manual selections are honoured but `language_verified=false`; `auto` falls back to the configured English route with a reason. Text analysis is metadata only and is not language identification.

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

### `GET /api/v1/auth/sessions`

Lists the authenticated user's sessions with creation, expiry, revocation, and `is_current` metadata. No token values are returned.

### `DELETE /api/v1/auth/sessions/{session_id}`

Revokes one of the authenticated user's sessions. The current session cannot be revoked here and returns HTTP 409.

### `GET /api/v1/admin/users`

Requires the `admin` role. Lists all users with id, email, display name, role, active state, and creation time. Non-admins receive HTTP 403.

### `PATCH /api/v1/admin/users/{user_id}`

Requires the `admin` role. Body: `{ "role": "user" | "admin", "is_active": true | false }`. At least one field is required. Updating the authenticated administrator's own record returns HTTP 409. Only changed field names are audited.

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

### `POST /api/v1/tts/synthesize`

Requires authentication. Accepts JSON with `text` (1–1000 characters) and an optional `language` string. Returns real `audio/wav` bytes from the configured provider with an `X-TTS-Provider` response header. The default provider is `none`, so this endpoint returns `503` until a verified provider is configured.

```json
{ "text": "Hello from local voice generation.", "language": null }
```

When `NAI_TTS_PROVIDER=sesame`, the backend calls the loopback-only Sesame service at `NAI_SESAME_SERVICE_URL` (default `http://127.0.0.1:9010`). That service refuses generation unless a locally produced SESAME-03 report confirms real audio from the pinned checkout; no external inference API is used. The audit log records only provider/model/text length/language metadata — never the request text or audio bytes.

Errors: `401` unauthenticated, `422` invalid JSON/text length, `503` no verified provider, service unavailable, or generation gate closed. See [`docs/sesame/SESAME_DEPLOYMENT.md`](../sesame/SESAME_DEPLOYMENT.md) for the CUDA-host setup sequence. No frontend playback control is wired yet.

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

### `GET /api/v1/tasks/tools`

Returns the authenticated user's available tool catalog. The current allow-list is exactly `clock`, `calculate`, `conversation.summary`, `reminder.create`, and `note.create`. Each entry includes a description, parameter contract, and `requires_confirmation`. Returns 401 when unauthenticated.

### `GET /api/v1/tasks`

Returns the authenticated user's most recent 50 task records, newest first. Responses include ID, tool, status, confirmation requirement, optional result, and timestamps. Stored arguments/side-effect payloads are never returned. Returns 401 when unauthenticated.

### `POST /api/v1/tasks`

Submits one allow-listed tool. Requires authentication. Body:

```json
{ "tool": "calculate", "arguments": { "expression": "2 + 3 * 4" } }
```

Unknown tools, unexpected/missing arguments, overlong text, out-of-range values, invalid arithmetic, or an unknown conversation return 422/404 as appropriate. Read-only tools (`clock`, `calculate`, `conversation.summary`) execute immediately and return HTTP 201 with `status: "completed"` and a result object. `calculate` uses a bounded AST evaluator, never `eval`.

Mutating tools (`reminder.create`, `note.create`) return HTTP 201 with `status: "awaiting_confirmation"` and no applied side effect. The backend stores the side-effect plan privately, bounds each user to `NAI_TASK_MAX_PENDING` pending records, and rejects memory creation while memory writes are disabled (403).

### `POST /api/v1/tasks/{id}/confirm`

Applies a pending mutating task. Requires authentication and exactly this body:

```json
{ "confirm": true }
```

Any other body returns 422. The stored side effect is revalidated against the current allow-list before execution; unknown or tampered payloads fail closed. Success returns HTTP 200 with `status: "completed"` and a resource ID. Unknown or other users' IDs return 404. Confirming a non-pending task returns 409. Failed confirmations are stored as `failed`, clear the payload, and return the underlying error without leaving the task `running`.

### `DELETE /api/v1/tasks/{id}`

Cancels one pending task owned by the authenticated user and clears its stored payload. Returns HTTP 204. Unknown or other users' IDs return 404; cancelling a non-pending task returns 409.

Task audit records contain only tool name, status, confirmation requirement, target ID, and correlation metadata. No reminder text, note content, or raw argument object is audited.

### `WS /ws/chat?token=<session_token>`

WebSocket chat stream. Client sends:

```json
{ "type": "message", "content": "Hello", "conversation_id": null }
```

Server emits `token` events, then `done` with conversation ID and timing, or `error`. The token is the same opaque value as the session cookie.

## Planned (not implemented)

- `POST /api/v1/speech/synthesize` — internal Sesame audio endpoint with timeouts and cleanup.
- Automatic LLM-driven tool planning from conversation text.
- Device/MQTT command endpoints.

## Conventions

- All timestamps are UTC ISO-8601.
- Errors use `{"detail": "..."}`; internal exceptions are not exposed.
- Every user-owned resource is scoped to the authenticated user; accessing another user's ID returns 404.
- Model runtimes remain server-side/loopback only. No external AI inference API is used.
