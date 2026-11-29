# NAI — Test Report

_Last updated 2026-11-29 after a bounded real-provider load/concurrency probe with psutil resource evidence._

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
| whisper.cpp | b5907 Windows CPU x64 installed; CLI reported version 1.9.6 at install time, but Smart App Control now blocks the unsigned `ggml-base.dll` on this host (see deployment section) |
| Docker | Not installed |
| ffmpeg | Not installed |
| git-lfs | Installed |

## Ollama installation and model pull (executed)

- Official `OllamaSetup.exe` v0.40.18 was downloaded and verified against the release `sha256sum.txt`: `ad2bb47aa969b21cf8dd81b2d9f9a6d5030270ed242ef55087118c37c510acc2`.
- Silent install completed; `ollama --version` → `ollama version is 0.40.18`.
- `GET http://127.0.0.1:11434/api/tags` succeeded on loopback.
- `ollama pull qwen3:4b` completed with `success`; `ollama list` reports `qwen3:4b`, ID `359d7dd4bcda`, size 2.5 GB.
- `ollama show qwen3:4b` reports architecture `qwen3`, 4.0B parameters, context length 262144, quantization `Q4_K_M`, and Apache-2.0 licence.

## Whisper.cpp installation (executed)

Command:

```powershell
.\scripts\setup_whisper.ps1
```

| Artifact | Verification |
| --- | --- |
| `whisper-bin-x64.zip`, release `b5907` | SHA-256 `ecca07b277d943e9b9f4712856a144b857271a6b333104e511e1988e80db582b` verified |
| `ggml-base.en.bin` | LFS `oid` SHA-256 `a03779c86df3323075f5e796cb2ce5029f00ec8869eee3fdfb897afe36c6d002` verified; 147,964,211 bytes |
| `ggml-small.en.bin` | LFS `oid` SHA-256 `c6138d6d58ecc8322097e0f987c32f1be8bb0a18532a3f88f734d1bbf9c41e5d` verified; 487,614,201 bytes |
| CLI smoke test | `third_party/whispercpp/bin/whisper-cli.exe --help` succeeded; health reports `whisper.cpp version: 1.9.6` |

Hugging Face `ETag`/`xetHash` values are not file SHA-256 digests; the LFS `oid` values above were used. Runtime binaries and weights are git-ignored under `third_party/whispercpp/` and are not committed. Model uses an English-only model by default; no external STT API is used.

## Backend and adapter tests (executed)

Command:

```powershell
.\.venv\Scripts\python.exe -m pytest backend/tests nai-runtime/text_to_speech/tests nai-runtime/task_engine/tests -q
```

Result: **153 passed, 1 warning in 21.00s** on the latest run (2026-11-29 rerun after the bounded load probe; originally 2026-11-27 after Phase 10 coverage fixes and Sesame infrastructure). Earlier runs were 92 passed (Phase 6 final), 83 passed (Phase 11), 58 passed (Phase 9), 54 passed (Phase 8), 43 passed (Phase 7), 35 passed (Phase 4 readiness), 22 passed after production guards, and 33 passed after Phase 3 STT tests.

The warning is a `StarletteDeprecationWarning` recommending `httpx2` for `TestClient`; it did not affect results.

Covered:

- Health endpoint and configuration exposure, including STT provider/model and production provider guards.
- AI health reporting with the deterministic mock provider.
- Registration, login, logout, session rejection, weak-password validation, and bcrypt hashing at rest.
- Text chat generation, conversation continuation, persistence, and history retrieval.
- Cross-user conversation isolation (other user receives 404).
- WebSocket token streaming, completion event, and unauthenticated rejection.
- Ollama adapter request/stream parsing using a mocked HTTP transport (no Ollama required), plus explicit errors for missing models, connection refusal, and read timeouts.
- STT factory/mock/disabled providers, WAV RIFF size and PCM validation, short/truncated/interrupted upload rejection, size/duration limits, auth, malformed content type, queue/concurrency behavior, silence handling, no raw-audio retention, and authenticated health.
- TTS chunking, WAV helpers/temporary-file cleanup, and honest Sesame "not verified" status.
- Sesame readiness diagnostics: pinned checkout check, CUDA/Python/ffmpeg/HF-cache detection, boolean-only token presence, blocker recording, and no audio generation.
- Phase 7: authenticated settings defaults/updates, user-owned memory CRUD, retention filtering/purge/clear, disabled-memory write blocks, cross-user 404 isolation, source-message ownership, request validation, metadata-only audits, unauthenticated 401s, and concurrent first-use settings creation.
- Phase 8: allow-listed tool discovery, bounded AST arithmetic, argument validation, immediate read-only execution, staged side effects, explicit confirmation, double-conflict/cancel behaviour, cross-user 404 isolation, pending bounds, payload clearing, and metadata-only audits.
- Phase 9: server-side admin bootstrap, role enforcement, self-update conflict, session listing/revocation, current-session protection, revoked-token rejection, and Bearer-header precedence over a stale cookie.
- Phase 6: disabled/fail-closed wake-word providers, blocked `openwakeword` detail, tests-only mock that never detects, production mock rejection, health/status disclosure, WAV/content-type/duration validation, authentication, and metadata-only audits.

Resolved during this session:

- Missing `greenlet` for SQLAlchemy async (added `SQLAlchemy[asyncio]` requirement).
- `SesameConfig.from_env()` slots-class default bug.
- Over-long token splitting in `chunk_text()`.
- WebSocket field mismatch (`content` from client mapped to `message` in the shared schema).
- Added `psutil` (7.2.2 verified) for resource sampling in the live benchmark script.
- Moved the STT fixture to `fixtures/stt_eval.json` because `tests/data/` matched the `.gitignore` `data/` rule; the evaluation script and report now reference the tracked path.
- Fixed truncated-WAV acceptance by validating the declared RIFF size; live interrupted-upload rejection passes.
- Fixed a first-use `UNIQUE constraint failed: user_settings.user_id` race when the browser loaded settings, memories, and the profile in parallel; `ensure_settings()` now uses dialect-aware `ON CONFLICT DO NOTHING`.
- Replaced native `window.prompt()`/`window.confirm()` memory editing and clearing with an inline editor and two-step confirmation because the embedded browser rejects `prompt()`.

## Frontend live smoke with mock provider (executed)

With `uvicorn backend.app.main:app --host 127.0.0.1 --port 8000` (default `NAI_AI_PROVIDER=mock`) and `npm.cmd run dev` on port 3000, the in-app browser was used to:

1. Open `http://localhost:3000/register` and create a unique local account.
2. Confirm redirect to `/chat` and the "No conversations yet" empty state.
3. Submit a message and observe the streamed deterministic mock answer appear in the transcript.
4. Confirm the conversation title appeared in the history sidebar after completion.

No browser console errors were observed. **This does not satisfy Sprint 2 acceptance**: the response came from the offline mock provider. The same flow was later repeated with `NAI_AI_PROVIDER=ollama`.

## Frontend checks (executed)

Commands: `npm.cmd run typecheck` and `npm.cmd run build`.

Result: typecheck clean; build succeeded with Next.js 15.5.29. Eleven static pages were generated, including `/admin` and `/tasks` alongside `/`, `/_not-found`, `/chat`, `/login`, `/register`, `/settings`, and `/status`. No application console errors were observed in the final Phase 2, Phase 3, Phase 7, Phase 8, or Phase 9 browser flows. The Phase 7 settings page was rechecked after replacing native dialogs; no `prompt()` error remained in the final inline-edit flow. Earlier deliberate non-admin 403 probes during Phase 9 verification are recorded as deliberate probes, not application faults.

## Bounded live load/concurrency probe (executed 2026-11-29)

Command:

```powershell
.\.venv\Scripts\python.exe scripts/live_load_check.py --requests 6 --concurrency 3 --timeout-seconds 240
```

Report: `reports/live_load_check.json`, generated `2026-11-29T12:07:46+00:00`. Acceptance: **6/6 checks passed, failed=0**.

| Measure | Result |
| --- | --- |
| Preflight | Backend `/health/ai` confirmed `ollama`, `available=true`, exact model `qwen3:4b`; Ollama `/api/tags` contained `qwen3:4b` |
| Requests | 6 authenticated `POST /api/v1/chat` calls, 6 HTTP 200, provider `ollama` on every response, 0 failures |
| Concurrency | Planned 3, observed maximum in flight 3 |
| Wall time / throughput | 114.248 s, 0.053 successful requests/s |
| Latency | min 14.03 s, mean 63.63 s, p50 74.73 s, p95/max 114.20 s |
| Resources | 204 psutil samples; peak system CPU 86.0%, system RAM 95.9%; backend 56.88 MB RSS / 11.5% CPU; Ollama 3258.27 MB RSS / 710.9% summed CPU |
| GPU | Unavailable (`nvidia-smi` not found); this is a CPU-only result |

The probe refuses to run without the real-provider preflight, caps requests at 20 and concurrency at 5, and never uses a mock provider or external inference API. It stores no password, token, email, or private prompt text. These numbers are evidence that the bounded load completed under the configured limit; they are **not** an SLA, quality score, or production capacity certification. The high latency and near-saturated RAM show this host is not a good capacity target for concurrent 4B inference.

## Phase 10 coverage fixes and Sesame infrastructure tests (executed 2026-11-27)

| Check | Result |
| --- | --- |
| Runtime settings validation | All 20 positive limits now validated; parametrized tests reject `0` and `-1` for each field |
| STT rate limit | Real in-process limiter with `limit=1`: first request 200, second 429 "Too many transcription requests" |
| STT queue saturation | Deliberately busy semaphore plus bounded wait yields 503 "Transcription queue is full" |
| Pending task bound | 10 staged reminders accepted, 11th returns 403; list length stays at 10 |
| Sesame evidence gate | 7 tests: missing/invalid evidence, commit mismatch, unverified generation, missing audio hash, valid evidence, WAV duration/RMS helpers |
| Sesame HTTP adapter | Mocked transport tests: loopback-only URL enforcement, fail-closed factory, health passthrough/failure, bearer token sent but never exposed, WAV/non-WAV/error synthesis paths |
| TTS endpoint | 401 anonymous, 503 with the default disabled provider, 422 empty text |
| Full suite | **153 passed, 1 warning in 21.00s** |

No CUDA device, Python 3.10, HF token, weights, or generated audio were used. The Sesame tests are gate/adapter/endpoint tests with mocked transports, not generation evidence. SESAME-02/03 remain BLOCKED on this host; see `docs/sesame/SESAME_DEPLOYMENT.md`.

## Local deployment verification (executed 2026-11-27)

Commands:

```powershell
.\scripts\start_local.cmd
.\scripts\start_local.cmd -Status
.\scripts\start_local.cmd -Stop
```

`scripts/start_local.ps1` starts the backend on `127.0.0.1:8000` with `NAI_AI_PROVIDER=ollama` and `NAI_STT_PROVIDER=whisper_cpp`, and the Next.js dev client on `127.0.0.1:3000` via Node directly (not the npm wrapper). It starts only listeners that are missing, writes logs/PIDs to git-ignored `logs/`, and prints live health. The `.cmd` wrapper avoids a system execution-policy change.

| Check | Result |
| --- | --- |
| Launcher lifecycle | `-Stop` terminated the full uvicorn and Next.js process trees (three processes each); a clean start re-established both listeners; `-Status` reported all endpoints |
| `scripts/live_integration_check.py` with real `qwen3:4b` | **12/12 passed, `failed=0`** (`reports/live_integration.json`), including registration, real chat, multi-turn context, long response, history, 401/404/422 paths, and WebSocket streaming |
| Health endpoints in browser | `/api/v1/health`, `/health/ai`, `/health/stt`, `/health/wake-word` all 200; no console errors |
| Status page | Gateway Online, Database ok, AI provider ollama OK; speech generation, speech recognition, and wake word reported Unavailable |
| Footer | Honest wording verified after edit; stale "speech recognition are active" claim absent |
| `npm.cmd run typecheck` / `npm.cmd run build` | Clean / succeeded with 11 static pages after the footer change |

Smart App Control on this host blocks the unsigned `third_party/whispercpp/bin/ggml-base.dll`: `whisper-cli.exe --version` exits `-1058471934` (`0xC0E90002`), STT health reports `whisper.cpp version check exited 3236495362`, and Code Integrity Events 3077/3033 reference policy `{0283ac0f-fff1-49ae-ada1-8a933130cad6}` with `VerifiedAndReputablePolicyState=1`. The current user is not an administrator, so this host policy cannot be changed here. Earlier STT acceptance runs remain valid historical evidence; live STT is unavailable in this deployment and no speech-recognition capability is claimed. See `reports/browser_deployment.json`.

Note: running `npm.cmd run build` while `next dev` is live overwrites the dev server's `.next` chunks and produces HTTP 500 until the frontend is restarted. The final browser check was performed after that restart.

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

## Phase 3 STT evaluation (executed)

Command:

```powershell
.\.venv\Scripts\python.exe scripts/evaluate_stt.py --model base.en --model small.en
```

Latest rerun output: `base.en: WER=8.1% RTF=0.592 cases=8`; `small.en: WER=8.94% RTF=2.352 cases=8`. Full report: `reports/stt_evaluation.json` (generated `2026-11-25T07:45:40Z`), dataset `fixtures/stt_eval.json`.

| Model | Cases | Mean WER | Mean RTF | Peak sampled CPU | Peak Python RSS | Noise WER | Silence output |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `base.en` | 8 | 8.1% | 0.592 | 58.6% | 41.9 MB | 0.0% | `You` |
| `small.en` | 8 | 8.94% | 2.352 | 57.4% | 44.6 MB | 0.0% | `[BLANK_AUDIO]` |

Fixtures were synthesized locally with `System.Speech` using `Microsoft David Desktop` and `Microsoft Zira Desktop`, both en-US. WER is measured on the local TTS → STT path after lowercase/punctuation normalization; it is **not** human-speech WER. CPU/RSS are sampled from the evaluation process; whisper.cpp model memory is memory-mapped. `base.en` remains the default because it was faster and slightly more accurate on this fixed fixture. Numbers such as "four seven two nine" were normalized to `4729`, so number-format accuracy is not claimed.

## Live STT → Ollama acceptance (executed)

Command:

```powershell
.\.venv\Scripts\python.exe scripts/live_stt_check.py
```

Result: **11/11 checks passed, 0 failed** with `NAI_STT_PROVIDER=whisper_cpp`, `NAI_WHISPER_MODEL_PATH=third_party/whispercpp/models/ggml-base.en.bin`, and `NAI_AI_PROVIDER=ollama` (`reports/live_stt.json`). The fixture question was `What is the capital of France?`; whisper.cpp transcribed it exactly and the real Ollama answer contained `The capital of France is Paris.`

| Check | Result |
| --- | --- |
| Health reports real `whisper_cpp` / `base.en` | PASS |
| AI provider is `ollama` | PASS |
| Transcription requires authentication (401) | PASS |
| Real English transcription of local fixture | PASS |
| Transcript drives real Ollama answer | PASS |
| Malformed audio rejected (422) | PASS |
| Interrupted/truncated upload rejected (422) | PASS |
| Silence handled without error | PASS |
| Second user can transcribe independently | PASS |
| Conversation isolation after voice flow (404) | PASS |
| No raw WAV files retained in `data/` | PASS |

## Phase 3 browser verification (executed)

Full evidence: `reports/browser_phase3.json`. The live backend used `ollama`/`qwen3:4b` and `whisper_cpp`/`base.en`; the frontend ran at `http://127.0.0.1:3000`.

- `/status` showed the real STT row `whisper_cpp/base.en — whisper.cpp version: 1.9.6`; speech generation remained unverified.
- Registration created a unique account and redirected to `/chat` with a session in `sessionStorage`.
- `navigator.mediaDevices.getUserMedia({audio:true})` returned `NotAllowedError: Permission denied`; no permission-grant tool was available. **Physical microphone capture was not verified.**
- To exercise the rest of the pipeline, `getUserMedia` was patched in-page to return a MediaStream carrying a locally synthesized speech fixture. MediaRecorder, `decodeAudioData`, resampling to 16 kHz mono, and PCM WAV encoding ran in the real browser. This is not physical-mic verification.
- The first transcription returned HTTP 200; the textarea contained exactly `What is the capital of France?` and was editable before sending.
- WebSocket chat streamed the real Ollama answer `Paris`; conversation history was created.
- A second synthetic recording showed Stop/Cancel controls; Stop produced `Recorded 2.5s — transcribing locally…` then a real `whisper_cpp/base.en` transcript in 1532 ms.
- Cancel returned `Recording cancelled.` and did not add a transcription request (3 before, 3 after).
- Chat Stop closed the WebSocket and returned to Ready. In two attempts the local answer finished before a partial token was captured, so no `[stopped]` assistant bubble was asserted.
- No browser console errors were observed. No raw audio or session token was written to the report or repository.

## Live frontend verification, text only (executed)

The Next.js dev server was run against the live Ollama-backed uvicorn process and driven in a browser:

- Registration succeeded and redirected to `/chat`.
- A message was streamed over `ws://127.0.0.1:8000/ws/chat?token=…`; the visible response was `OK`, with the UI showing "Generating response…" during inference.
- After reload, the conversation and both messages were restored from the backend (`GET /api/v1/conversations` and `GET /api/v1/conversations/{id}/messages` both HTTP 200).
- `/status` reported Gateway Online, Database ok, AI provider `ollama`, and model `qwen3:4b`.
- A whitespace-only message was rejected client-side without starting generation.
- No browser console errors were observed.

## Phase 4 Sesame readiness diagnostic (executed)

Command:

```powershell
.\.venv\Scripts\python.exe scripts/check_sesame_readiness.py
```

Exit code 0. Report: `reports/sesame_readiness.json`. Result: `acceptance_ready=false`, `generation_enabled=false`, **6 blockers**.

| Check | Status | Observed |
| --- | --- | --- |
| Pinned checkout | PASS | `daed31e6d42cf71873999075de204fa37d2acec3` |
| CUDA GPU | BLOCK | `nvidia-smi` not found on PATH |
| Python | BLOCK | 3.15.1; recommended 3.10 |
| Hugging Face token | BLOCK | Not configured (boolean only; token value never written) |
| `sesame/csm-1b` cache | BLOCK | Not cached or downloaded |
| Isolated environment | BLOCK | `.venv-sesame` absent |
| ffmpeg | BLOCK | Not installed on PATH |

The diagnostic did **not** install dependencies, download weights, run the official example, or generate audio. No external inference was called. The adapter remains non-generating and SESAME-02/03 remain blocked. See `docs/sesame/SESAME_COMPATIBILITY.md`.

## Sesame official example

**Not run.** The repository was cloned and inspected, but model access, dependencies, and CUDA hardware are not ready. See `docs/sesame/SESAME_COMPATIBILITY.md`.

## Phase 7 memory browser verification (executed)

Full evidence: `reports/browser_phase7.json`. The backend ran with `NAI_AI_PROVIDER=mock` and `NAI_STT_PROVIDER=mock`; no LLM or STT inference was under test. The frontend ran at `http://127.0.0.1:3000`.

- Registration produced an authenticated session; `/settings` loaded profile, settings, and memories in parallel.
- An initial pre-fix parallel load exposed a `GET /api/v1/memories` 500 caused by duplicate first-use `UserSettings` inserts. After the upsert fix, `GET /api/v1/auth/me`, `GET /api/v1/settings`, and `GET /api/v1/memories` all returned HTTP 200.
- `PATCH /api/v1/settings` saved a 14-day retention value and toggled memory enable/disable with HTTP 200.
- `POST /api/v1/memories` returned 201; inline edit returned 200; delete returned 204.
- With memory disabled, the switch reported `aria-checked=false`, `Add memory` and `Edit` were disabled, `Delete` stayed enabled for data removal, and re-enabling restored `aria-checked=true`.
- `POST /api/v1/memories/purge` returned 200 with zero expired entries. The two-step `Clear all` confirmation returned 200 and deleted one entry.
- Unauthenticated `GET /api/v1/memories` returned 401. A second registered user saw their own profile and the `No saved memories.` empty state.
- No session token, password, raw audio, or synthetic memory text was written to the report or repository.

## Phase 8 allow-listed task browser verification (executed)

Full evidence: `reports/browser_phase8.json`. The backend ran with `NAI_AI_PROVIDER=mock` and `NAI_STT_PROVIDER=mock`; no LLM or STT inference was under test, so these mock providers are not real-provider acceptance evidence. The frontend ran at `http://127.0.0.1:3000`.

- The Tasks navigation link opened `/tasks`, and `GET /api/v1/tasks/tools` returned HTTP 200 with exactly `clock`, `calculate`, `conversation.summary`, `reminder.create`, and `note.create`; mutating tools were marked as requiring confirmation.
- `calculate` completed immediately with HTTP 201 and a completed history row. This exercises only the bounded arithmetic tool, not an LLM planner.
- `reminder.create` returned HTTP 201 with `awaiting_confirmation` and showed the explicit confirmation panel. Nothing was applied until the separate confirmation request.
- Cancel returned HTTP 204, removed the confirmation panel, and changed the history row to `cancelled`.
- A second staged reminder was confirmed with HTTP 200, changed to `completed`, and returned a created resource ID.
- A deliberate `GET /api/v1/tasks` probe without credentials returned HTTP 401. A second registered user saw their own empty task history rather than the first user's tasks.
- No application console errors were observed. No session token, password, reminder/note text, raw audio, database file, or model weight was written to the report or repository.

## Phase 9 roles and sessions browser verification (executed)

Full evidence: `reports/browser_phase9.json`. The backend ran with `NAI_AI_PROVIDER=mock` and `NAI_STT_PROVIDER=mock`; role and session controls do not perform text or speech inference, so the mock configuration is not real-provider acceptance evidence. The frontend ran at `http://127.0.0.1:3000`.

- A registration using the server-configured bootstrap email returned `role=admin`; a normal registration returned `role=user`.
- The admin session saw the Admin header link and `GET /api/v1/admin/users` returned HTTP 200 with the user list. A non-admin session had no Admin link and a direct API request returned HTTP 403 with `Admin role required`.
- The administrator's own row had Role, Access, and Save disabled; direct self-update is rejected by the API with HTTP 409.
- Changing another user's role to admin and toggling their access to disabled then active produced three HTTP 200 PATCH responses with the expected field values.
- A user with two browser sessions saw one marked `current` (Revoke disabled) and one older session (Revoke enabled). Revoking the older session returned HTTP 204, updated the row to `revoked`, and a direct fetch with that token returned HTTP 401.
- During verification a stale shared cookie was observed taking precedence over an explicit bearer token. `extract_token()` was changed to prefer the Authorization header and a regression test was added; the final browser flows used the corrected build.
- No session token, password, or test-user content was written to the report or repository.

## Phase 11 model discovery and evaluation (executed)

- Discovery used primary-source model cards and public API metadata only; no model repository, weight, or dataset was downloaded during discovery.
- `docs/models/MODEL_DISCOVERY.md` and `MODEL_COMPARISON.md` record candidates, licences, coverage, and rejection reasons. NaijaVox-2.0 (Apache-2.0, all five varieties, pinned revision `22b94de94e59419cc9d6e25e6eaeceb1f1c42d00`) was selected as the first downloadable candidate.
- Publisher WERs (Pidgin 14.7%, Nigerian English 19.6%, Yoruba 22.3%, Hausa 25.8%, Igbo 30.5%) are explicitly self-reported on 50 samples/language and are **not** local results.
- Secure manager tests cover exact URL allow-listing, pinned revisions, SHA-256/size checks, observed-hash detection of same-size edits, disk/limit ceilings, removal, capability promotion, and explicit no-shell runtime runners. Backend tests now point `NAI_MODEL_ROOT` at a temporary directory so admin-removal tests cannot delete operator downloads (DEC-044).
- API tests cover `/api/v1/languages`, `/api/v1/models`, `/api/v1/health/tts`, admin-only model controls, and transcription route metadata. `/api/v1/health/tts` reports `available=false`; no generated audio is claimed.
- Backend/runtime tests: **83 passed, 1 warning in 14.74s**. From `frontend/`, `npm.cmd run typecheck` was clean and `npm.cmd run build` succeeded with 11 static pages; the root-level npm commands correctly fail because `package.json` lives in `frontend/`.
- Operator downloads completed: `naijavox-2.0` is `DOWNLOADED` / `FILE_INTEGRITY_VERIFIED` (publisher SHA-256 on the 3.09 GB weight; size plus observed SHA-256 on six unpinned files), and `naijavox-2.0-samples` is `DOWNLOADED` / `FILE_HASHES_VERIFIED` (all ten WAVs).
- The isolated `.venv-nlp` runtime was pinned after three real, recorded blockers: Transformers 5.24.1 could not import with the only Python 3.15 PyTorch wheel (`NP_SUPPORTED_MODULES`), Transformers 4.48.3 needed protobuf, and low-memory loading needed accelerate. The final pins are `torch==2.15.0`, `transformers==4.48.3`, `protobuf==7.36.2`, `accelerate==1.16.0`, plus soundfile/jiwer/numpy/psutil (DEC-045).
- Real ASR evidence is in `reports/naijavox_evaluation.json`: `status=COMPLETED_SMOKE`, 10/10 publisher samples transcribed locally on CPU with `torch.float16`, publisher decoder prompt, tokenizer rebuilt from the hashed local `tokenizer.json`, `max_new_tokens` capped from 448 to 444, no blockers, no external inference.
- Measured smoke results: overall strict WER **0.7652**, normalised WER **0.7495**; per-language strict WER means Pidgin 0.1266, Nigerian English 1.3947, Yoruba 1.0147, Hausa 0.8688, Igbo 0.4214; mean RTF 5.23×–17.94×. These are two samples per language and **fail acceptance**; `mark-verified` was not run and no language route was promoted.
- Ten published samples are a smoke test only. The full report includes per-sample references, hypotheses, hashes, durations, inference seconds, WER/CER/RTF, dtype reason, and resource snapshot. No score from a failed or blocked run was fabricated.

## Phase 6 wake word discovery and fail-closed interfaces (executed)

- Discovery used the official openWakeWord README and the `openwakeword==0.6.0` wheel metadata. Code is Apache-2.0; pretrained models are CC BY-NC-SA 4.0; the pretrained list is English-only and contains no `hey nai`; `onnxruntime<2,>=1.10.0` is required.
- Local checks: `pip index versions openwakeword` found 0.6.0, `pip index versions onnxruntime` found no matching distribution, `find_spec` reported both `openwakeword=False` and `onnxruntime=False`, and `py -0p` listed only Python 3.15.
- During discovery on 2026-11-25, `.\.venv\Scripts\python.exe scripts/check_wake_word_readiness.py` exited 0 with `acceptance_ready=False`, `detection_enabled=False`, `activation_tested=False`, `false_alarm_rate_measured=False`, and **6 blockers**. No package was installed, no model downloaded, no microphone opened, and no audio evaluated at that stage.
- The wake-word contract, configuration, public health endpoints, and authenticated metadata-only WAV evaluation API were added. Tests cover disabled/openwakeword/mock fail-closed results, production mock rejection, health disclosure, WAV/content-type/duration validation, authentication, and metadata-only audits: **14 passed, 1 warning in 6.87s** for `test_wake_word.py`, `test_config.py`, and `test_health.py`.
- No activation rate, confidence, latency, or false-alarm rate is reported; Phase 6 remains BLOCKED. See `docs/wake_word/WAKE_WORD_DISCOVERY.md`.
- Browser verification on 2026-11-26: the live Status page showed `Wake word: DISABLED — Wake word detection is disabled; no activation has been tested.` and `Unavailable`. `/api/v1/health`, `/health/ai`, `/health/stt`, and `/health/wake-word` all returned HTTP 200; console errors were empty. Evidence: `reports/browser_phase6.json`. This is disclosure evidence only.

## Phase 6 wake word isolated runtime and evaluator (executed 2026-11-26)

- The Python 3.15 backend cannot load `onnxruntime` (no wheel). uv-managed Python 3.11.18 was downloaded but its interpreter was blocked by Windows Application Control when loading native modules. A signed Python 3.11.9 installer was downloaded from python.org with verified SHA-256 `5EE42C4EEE1E6B4464BB23722F90B45303F79442DF63083F05322F1785F5FDDE` and installed user-local without changing PATH.
- `scripts/setup_wakeword.ps1` builds `.venv-wakeword/` with pinned `pip==26.3`, `numpy==1.26.4`, `onnxruntime==1.32.0`, `openwakeword==0.6.0`. An interrupted install corrupted `numpy` and `tqdm` (null bytes), so the environment was deleted and rebuilt cleanly. Verified imports: `onnxruntime=1.32.0`, `openwakeword=0.6.0`, `numpy=1.26.4` (plus `sklearn`, `scipy`, `tqdm`). No model or audio was downloaded.
- `scripts/check_wake_word_readiness.py --python .venv-wakeword\Scripts\python.exe` now imports packages in the selected interpreter and reports real versions. An earlier 30 s probe timeout falsely produced 10 blockers; after raising it to 120 s the report shows `acceptance_ready=False` with **4** honest capability blockers: provider `none`, no local `hey nai` model, no activation test, and no false-alarm measurement. Evidence: `reports/wake_word_readiness.json`.
- `scripts/evaluate_wake_word.py` was exercised on its fail path with a fake model hash and missing directories: `measurement_complete=false blockers=1`, `capability_claimed=false` in `reports/wake_word_evaluation.json`. No detector, model, or audio was used. The script requires an exact pinned SHA-256, valid 16 kHz/16-bit mono WAVs, and both positive and negative sets before it will report measurements.
- These are runtime and tooling checks only. No activation, confidence, latency, or false-alarm figure was measured, and no capability is claimed. See `docs/wake_word/WAKE_WORD_EVALUATION.md`.

## Live chat SQLite lock fix (executed)

- A live chat returned HTTP 500 with `sqlalchemy.exc.OperationalError: database is locked` while inserting a user message. Cause: the HTTP and WebSocket chat paths held a SQLite write transaction open across slow local Ollama generation, blocking a second write.
- Both paths now commit the user message before inference and commit the assistant message plus audit after inference. Regression check: two simultaneous real `qwen3:4b` chats through the live server both returned HTTP 200 with non-empty answers; `backend/tests/test_chat.py` and `backend/tests/test_health.py` passed 5/5 after the change.
- This does not change provider behaviour: the live backend still used `NAI_AI_PROVIDER=ollama` and `NAI_STT_PROVIDER=whisper_cpp`.
- On 2026-11-26 a backend restart failed because Windows Application Control blocked the SQLAlchemy 2.1.9 compiled extension (`_processors_cy`). SQLAlchemy was reinstalled as the pure-Python `2.0.58` wheel, still within the repository's `>=2.0,<3` constraint. Import, live health, and the full **92-test** suite passed afterwards; no application code changed.

## Not yet verified

- Physical microphone capture and OS permission in a real user session.
- Different human English accents or non-English languages (only two en-US synthesis voices are installed).
- Sesame CSM official example, generated audio, latency/RAM/GPU, and the complete audible voice loop.
- PostgreSQL deployment and Docker Compose (Docker not installed).
- Automatic LLM-driven tool selection from conversation text and prompt-injection resistance for such a planner (not enabled).
- Higher-concurrency or GPU-backed capacity testing beyond the bounded probe above, Nigerian-language acceptance evaluation (only a candidate smoke test is available), and device/IoT integration.
- Automatic language identification and any Nigerian-language TTS output.
- Wake-word activation, false-alarm rate, latency, and any `hey nai` model evaluation (the isolated runtime is ready; a pinned model and real positive/negative audio remain unavailable).
