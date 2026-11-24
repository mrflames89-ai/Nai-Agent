# NAI — Test Report

_Last updated 2026-11-24 after first verification run._

No result below is claimed unless the command was actually executed on this host.

## Environment inspection (executed)

| Check | Result |
| --- | --- |
| OS | Windows 11 Pro, build 26300 |
| CPU | Intel Core Ultra 5 125U, 12 cores / 14 logical processors |
| RAM | 15.48 GB total, ~1.5 GB free at inspection |
| GPU | Intel Graphics, no NVIDIA/CUDA device detected |
| Git | 2.56.0.windows.2 |
| Python (system) | 3.15.1; backend venv at `.venv` |
| Node.js | 22.23.4 |
| npm / npx | 10.9.9 (use `npm.cmd` / `npx.cmd`) |
| Ollama | Not installed |
| Docker | Not installed |
| ffmpeg | Not installed |
| git-lfs | Installed |

## Backend and adapter tests (executed)

Command:

```powershell
.\.venv\Scripts\python.exe -m pytest backend/tests nai-runtime/text_to_speech/tests -q
```

Result: **17 passed, 1 warning in 2.96s**.

The warning is a `StarletteDeprecationWarning` recommending `httpx2` for `TestClient`; it did not affect results.

Covered:

- Health endpoint and configuration exposure.
- AI health reporting with the deterministic mock provider.
- Registration, login, logout, session rejection, and weak-password validation.
- Password hashing at rest (no plaintext match in stored hash).
- Text chat generation, conversation continuation, persistence, and history retrieval.
- Cross-user conversation isolation (other user receives 404).
- WebSocket token streaming, completion event, and unauthenticated rejection.
- Ollama adapter request/stream parsing using a mocked HTTP transport (no Ollama required).
- TTS chunking, WAV helpers/temporary-file cleanup, and honest Sesame "not verified" status.

Resolved during this session:

- Missing `greenlet` for SQLAlchemy async (added `SQLAlchemy[asyncio]` requirement).
- `SesameConfig.from_env()` slots-class default bug.
- Over-long token splitting in `chunk_text()`.
- WebSocket field mismatch (`content` from client mapped to `message` in the shared schema).

## Frontend build (executed)

Command: `npm.cmd run build`

Result: **build succeeded** with Next.js 15.5.29. Nine static pages generated: `/`, `/_not-found`, `/chat`, `/login`, `/register`, `/settings`, `/status`. TypeScript validation passed during the build.

## Installed dependency versions observed

| Package | Version |
| --- | --- |
| FastAPI | 0.165.0 |
| SQLAlchemy | 2.1.9 |
| Pydantic | 2.14.4 |
| pydantic-settings | 2.16.3 |
| httpx | 0.28.1 |
| uvicorn | 0.54.0 |
| pytest | 9.2.0 |
| bcrypt | 5.0.0 |
| aiosqlite | 0.22.1 |
| Next.js | 15.5.29 |

## Performance measurements

| Metric | Value | Status |
| --- | --- | --- |
| Qwen3 4B tokens/s | Not measured | Blocked — Ollama not installed |
| Sesame time-to-first-audio | Not measured | Blocked — official example not run |
| Sesame total generation time | Not measured | Blocked |
| Sesame RAM/GPU usage | Not measured | Blocked |

## Sesame official example

**Not run.** The repository was cloned and inspected, but model access, dependencies, and CUDA hardware are not ready. See `docs/sesame/SESAME_COMPATIBILITY.md`.

## Not yet verified

- Real Ollama connection and Qwen3 4B quality/latency.
- Browser interaction against a live uvicorn process (only Next.js production build and FastAPI TestClient were exercised).
- PostgreSQL deployment and Docker Compose (Docker not installed).
- Any speech recognition or speech generation behaviour.
