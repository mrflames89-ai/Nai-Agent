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
| Ollama | v0.40.18 installed at `%LOCALAPPDATA%\Programs\Ollama\ollama.exe`; loopback API healthy |
| Docker | Not installed |
| ffmpeg | Not installed |
| git-lfs | Installed |

## Ollama installation and model pull (executed)

- Official `OllamaSetup.exe` v0.40.18 was downloaded and verified against the release `sha256sum.txt`: `ad2bb47aa969b21cf8dd81b2d9f9a6d5030270ed242ef55087118c37c510acc2`.
- Silent install completed; `ollama --version` → `ollama version is 0.40.18`.
- `GET http://127.0.0.1:11434/api/tags` succeeded on loopback.
- `ollama pull qwen3:4b` completed with `success`; `ollama list` reports `qwen3:4b`, ID `359d7dd4bcda`, size 2.5 GB.
- `ollama show qwen3:4b` reports architecture `qwen3`, 4.0B parameters, context length 262144, quantization `Q4_K_M`, and Apache-2.0 licence.

## Backend and adapter tests (executed)

Command:

```powershell
.\.venv\Scripts\python.exe -m pytest backend/tests nai-runtime/text_to_speech/tests -q
```

Result: **17 passed, 1 warning in 2.96s** (initial run); **20 passed, 1 warning in 3.79s** after Sprint 2 adapter hardening; **20 passed, 1 warning in 3.32s** after the timeout default change; **22 passed, 1 warning in 3.76s** after adding the production mock-provider guard (same command).

The warning is a `StarletteDeprecationWarning` recommending `httpx2` for `TestClient`; it did not affect results.

Covered:

- Health endpoint and configuration exposure.
- AI health reporting with the deterministic mock provider.
- Registration, login, logout, session rejection, and weak-password validation.
- Password hashing at rest (no plaintext match in stored hash).
- Text chat generation, conversation continuation, persistence, and history retrieval.
- Cross-user conversation isolation (other user receives 404).
- WebSocket token streaming, completion event, and unauthenticated rejection.
- Ollama adapter request/stream parsing using a mocked HTTP transport (no Ollama required), plus explicit errors for missing models (`404`/JSON `error`), connection refusal, and read timeouts.
- TTS chunking, WAV helpers/temporary-file cleanup, and honest Sesame "not verified" status.

Resolved during this session:

- Missing `greenlet` for SQLAlchemy async (added `SQLAlchemy[asyncio]` requirement).
- `SesameConfig.from_env()` slots-class default bug.
- Over-long token splitting in `chunk_text()`.
- WebSocket field mismatch (`content` from client mapped to `message` in the shared schema).
- Added `psutil` (7.2.2 verified) for resource sampling in the live benchmark script.

## Frontend live smoke with mock provider (executed)

With `uvicorn backend.app.main:app --host 127.0.0.1 --port 8000` (default `NAI_AI_PROVIDER=mock`) and `npm.cmd run dev` on port 3000, the in-app browser was used to:

1. Open `http://localhost:3000/register` and create a unique local account.
2. Confirm redirect to `/chat` and the "No conversations yet" empty state.
3. Submit a message and observe the streamed deterministic mock answer appear in the transcript.
4. Confirm the conversation title appeared in the history sidebar after completion.

No browser console errors were observed. **This does not satisfy Sprint 2 acceptance**: the response came from the offline mock provider. The same flow must be repeated with `NAI_AI_PROVIDER=ollama`.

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

## Benchmark script validation (executed, not a model measurement)

`scripts/benchmark_ollama.py` was first run against a temporary local fake Ollama endpoint on `127.0.0.1:11435` using the backend venv to validate the script itself. **The fake-endpoint numbers were not performance measurements and are not reported.** A real measured run against loopback Ollama was then completed; the results below come only from that run (`reports/ollama_benchmark.json`).

## Live Ollama end-to-end check (executed)

Command:

```powershell
.\.venv\Scripts\python.exe scripts/live_integration_check.py
```

Result: **12/12 checks passed, 0 failed** with `NAI_AI_PROVIDER=ollama` and model `qwen3:4b` (`reports/live_integration.json`). This is the real-provider acceptance, not the mock.

| Check | Result |
| --- | --- |
| AI health reports `ollama` / `qwen3:4b` | PASS |
| Unavailable model returns HTTP 404 | PASS |
| Registration | PASS |
| Basic QA returns real model output (`NAI LOCAL INFERENCE OK`) | PASS |
| Multi-turn context (follow-up + context calls) | PASS |
| Context answer mentions `blue` | PASS |
| Long response (987 chars) | PASS |
| Conversation history (8 messages) | PASS |
| Invalid empty message → HTTP 422 | PASS |
| Unauthenticated chat → HTTP 401 | PASS |
| Unknown conversation → HTTP 404 | PASS |
| WebSocket streaming (19 token deltas, final `done` event) | PASS |

## Performance measurements (real `qwen3:4b`, CPU only)

Command:

```powershell
.\.venv\Scripts\python.exe scripts/benchmark_ollama.py --ollama-exe C:\Users\CYBER LAB\AppData\Local\Programs\Ollama\ollama.exe
```

Exit code 0. Report: `reports/ollama_benchmark.json`. Model metadata from `POST /api/show`: family `qwen3`, `4.0B`, `Q4_K_M`, `gguf`; CLI `ollama version is 0.40.18`; no NVIDIA/CUDA GPU detected.

| Scenario | Visible answer | Thinking chars | TTFT (s) | Total (s) | Eval tokens | Tokens/s | Peak system CPU |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Basic QA | 281 chars / 38 words | 1247 | 28.466 | 33.855 | 289 | 8.68 | 84.5% |
| Multi-turn context | 5 chars (`Blue.`) | 776 | 20.628 | 21.389 | 178 | 8.63 | 81.5% |
| Long response | 1911 chars / 241 words | 1962 | 46.731 | 84.462 | 716 | 8.57 | 81.0% |

Tokens/s is taken directly from Ollama's `eval_count / eval_duration`, not estimated from words. TTFT is measured to the first visible content token, so it includes Qwen3 reasoning time. Qwen3 thinking was enabled by default; the benchmark records thinking separately and leaves headroom (512/512/1024 `num_predict`) so a visible answer is always produced. An earlier run with 128/96/400 caps produced empty visible answers and **was discarded as invalid for acceptance**.

Peak Ollama process RSS sampled during the runs was 71.67–72.08 MB. This is process RSS only; GGUF weights on Windows are memory-mapped, so this figure is **not** the total model memory footprint and must not be reported as such.

| Metric | Value | Status |
| --- | --- | --- |
| Qwen3 4B tokens/s | 8.57–8.68 (mean ≈ 8.63), CPU only | Measured |
| Sesame time-to-first-audio | Not measured | Blocked — official example not run |
| Sesame total generation time | Not measured | Blocked |
| Sesame RAM/GPU usage | Not measured | Blocked |

## Live frontend verification (executed)

The Next.js dev server was run against the live Ollama-backed uvicorn process and driven in a browser:

- Registration succeeded and redirected to `/chat`.
- A message was streamed over `ws://127.0.0.1:8000/ws/chat?token=…`; the visible response was `OK`, with the UI showing "Generating response…" during inference.
- After reload, the conversation and both messages were restored from the backend (`GET /api/v1/conversations` and `GET /api/v1/conversations/{id}/messages` both HTTP 200).
- `/status` reported Gateway Online, Database ok, AI provider `ollama`, and `Model: qwen3:4b — Ollama reachable; model qwen3:4b is present.`
- A whitespace-only message was rejected client-side without starting generation.
- No browser console errors were observed.

## Sesame official example

**Not run.** The repository was cloned and inspected, but model access, dependencies, and CUDA hardware are not ready. See `docs/sesame/SESAME_COMPATIBILITY.md`.

## Not yet verified

- PostgreSQL deployment and Docker Compose (Docker not installed).
- Any speech recognition or speech generation behaviour.
