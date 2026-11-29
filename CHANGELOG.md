# NAI — Changelog

## 2026-11-29

### NAI-019 bounded live load/concurrency probe

#### Added

- `scripts/live_load_check.py`: real-provider preflight, bounded authenticated chat load, observed in-flight concurrency, psutil CPU/RAM sampling, and a JSON report. It refuses to run unless the backend reports `ollama` and Ollama confirms the exact model tag; requests are capped at 20 and concurrency at 5.
- `reports/live_load_check.json` with the executed 2026-11-29 evidence.

#### Changed

- `TEST_REPORT.md`, `PROJECT_STATUS.md`, `TASK_BOARD.md`, `ROADMAP.md`, `DECISIONS.md`, and README record the bounded load result and its limits. NAI-019 is closed as a bounded CPU probe, not a production capacity certification.

#### Verified

- Real loopback stack: backend `ollama` / `qwen3:4b`, Ollama `/api/tags`, 6/6 authenticated chats HTTP 200, provider `ollama` on every response, observed max in flight 3/3, 0 failures.
- 204 psutil samples: peak system CPU 86.0%, system RAM 95.9%, backend RSS 56.88 MB / CPU 11.5%, Ollama RSS 3258.27 MB / summed CPU 710.9%. No GPU was reported.
- Acceptance 6/6 checks passed; no mock provider, external inference, tokens, passwords, emails, or private prompts in the report.

#### Known limitations

- CPU-only host, 6 requests, concurrency 3, mean latency 63.63 s and near-saturated RAM. No SLA, production capacity, GPU, or higher-concurrency claim is made.

## 2026-11-27

### Local deployment (completed phases; ready for manual testing)

#### Added

- `scripts/start_local.ps1` and `scripts/start_local.cmd`: one-command loopback deployment with `NAI_AI_PROVIDER=ollama` and `NAI_STT_PROVIDER=whisper_cpp`, `-Status`/`-Stop` modes, full process-tree shutdown, live health output, and logs/PIDs under git-ignored `logs/`. The `.cmd` wrapper avoids changing the system execution policy; mock providers are never enabled.
- `reports/browser_deployment.json`: live Status page rows, four 200 health endpoints, no console errors, honest footer, and the host Smart App Control limitation.

#### Changed

- README and `docs/development/SETUP.md` now lead with the launcher and document the Smart App Control STT block.
- Footer no longer claims speech recognition is active; it points to the Status page for live capability state.

#### Verified

- Launcher lifecycle: `-Stop` terminated both uvicorn and Next.js process trees; a clean start re-established both listeners; `-Status` reported all endpoints.
- `scripts/live_integration_check.py` with real `qwen3:4b`: **12/12 passed, `failed=0`**, including streaming and error paths (`reports/live_integration.json`).
- `npm.cmd run typecheck` clean and `npm.cmd run build` succeeded (11 static pages) after the footer change; production build was run while `next dev` was live, so the dev server was restarted before the final browser check.

#### Known limitations

- Speech recognition is `unavailable` in this deployment: Smart App Control blocks unsigned `third_party/whispercpp/bin/ggml-base.dll` (Code Integrity Events 3077/3033, `VerifiedAndReputablePolicyState=1`), and the session user is not an administrator. Text chat and all other completed phases work; no STT capability is claimed. Earlier STT acceptance evidence remains historical, not a live claim here.
- Phase 4/6/11 capability blockers remain unchanged; nothing was trained, downloaded, or promoted on this host in this pass.

### Phase 10 coverage fixes and Sesame deployment infrastructure

#### Added

- Sesame infrastructure for a teammate's CUDA laptop: isolated `scripts/setup_sesame.ps1` (Python 3.10, CUDA torch wheels, pinned deps/checkout), `scripts/evaluate_sesame.py` (real local audio evidence), `scripts/start_sesame.ps1/.cmd` (loopback service), `gate.py`, `engine.py`, and `service.py`.
- `SesameHTTPService` backend adapter (loopback-only, optional bearer token, no torch in the backend) and authenticated `POST /api/v1/tts/synthesize` with metadata-only audits.
- `docs/sesame/SESAME_DEPLOYMENT.md` with the exact pull → setup → evidence → service → backend sequence and privacy boundaries.
- Tests for the evidence gate, WAV helpers, the HTTP adapter with mocked transport, and the TTS endpoint; real tests for STT 429/503 and pending-task cap.

#### Changed

- All 20 positive runtime settings are now validated; previously unvalidated auth/STT/LLM rate, timeout, and token limits are covered by parametrized tests.
- `.gitignore` excludes `.venv-sesame/` and `reports/sesame_audio/`; `.env.example` documents the optional Sesame variables.

#### Verified

- Full suite **153 passed, 1 warning in 21.00s**; PowerShell scripts pass parser checks; evaluator and service import cleanly in the backend venv without torch.
- Gate tests confirm generation is refused with missing/invalid evidence, mismatched commit, unverified generation, or missing hash.
- Adapter tests confirm loopback enforcement, fail-closed factory/health, token sent but never exposed, and WAV/error handling.

#### Known limitations

- SESAME-02/03 remain BLOCKED here: no CUDA GPU, Python 3.10, HF token, weights, or generated audio on this host. The service and adapter tests are mocked, not generation evidence. No frontend playback UI is wired yet.

## 2026-11-26

### Phase 6 — Wake word continuation (runtime and evidence tooling; acceptance still blocked)

#### Added

- `scripts/setup_wakeword.ps1`: reproducible, isolated Python 3.11.9 wake runtime pinned to `pip==26.3`, `numpy==1.26.4`, `onnxruntime==1.32.0`, and `openwakeword==0.6.0`; verifies the signed installer SHA-256 when bootstrapping and downloads no model.
- `scripts/evaluate_wake_word.py`: local-only evaluator requiring an exact model SHA-256, validating 16 kHz/16-bit mono WAVs, measuring activation rate (Wilson 95%), false activations/hour, and frame latency, writing per-clip hashes and `capability_claimed=false`.
- `docs/wake_word/WAKE_WORD_EVALUATION.md` with the measurement command and acceptance gates; `.env.example`, `SECURITY.md`, and discovery docs updated for the isolated runtime and synthetic-audio limitation.
- `reports/browser_phase6.json`: live Status page showed `Wake word: DISABLED — Wake word detection is disabled; no activation has been tested.` / `Unavailable`; four health endpoints returned 200 and console errors were empty.

#### Changed

- `scripts/check_wake_word_readiness.py` now probes a selected `--python` interpreter by actually importing packages (catching corrupted installs), reports real versions, and uses a 120 s timeout for cold openWakeWord imports.
- Backend SQLAlchemy moved from 2.1.9 to the pure-Python 2.0.58 wheel after Windows Application Control blocked the 2.1.9 native `_processors_cy` extension; the `>=2.0,<3` requirement was unchanged.

#### Verified

- Isolated runtime imports: `onnxruntime=1.32.0`, `openwakeword=0.6.0`, `numpy=1.26.4`; readiness report now `acceptance_ready=false` with **4** honest capability blockers (provider `none`, no `hey nai` model, no activation test, no false-alarm measurement).
- Evaluator fail path with a fake hash and missing model/audio: `measurement_complete=false blockers=1` in `reports/wake_word_evaluation.json`.
- Backend health restored with `ollama` + `whisper_cpp`; full backend/runtime suite **92 passed, 1 warning in 22.65s**.

#### Known limitations

- No `hey nai` model, real positive/negative audio set, activation test, or false-alarm measurement exists. Phase 6 remains BLOCKED; no detection, confidence, latency, or false-alarm figure is claimed.

## 2026-11-25

### Phase 6 — Wake word (discovery and fail-closed interfaces; acceptance blocked)

#### Added

- `docs/wake_word/WAKE_WORD_DISCOVERY.md` with official openWakeWord findings, licence/runtime constraints, and explicit rejection of relabelling a pretrained English phrase as `hey nai`.
- Runtime-neutral wake-word contract with disabled, fail-closed `openwakeword`, and tests-only mock providers; the mock never returns a positive detection.
- Wake-word configuration, public status fields, `GET /api/v1/health/wake-word`, a wake-word check in `GET /api/v1/health`, and Status-panel disclosure.
- Authenticated `POST /api/v1/wake-word/evaluate` with PCM WAV validation, per-user rate limiting, no raw-audio retention, and metadata-only audit records.
- `scripts/check_wake_word_readiness.py` and `reports/wake_word_readiness.json` (initially `acceptance_ready=false`, 6 blockers).

#### Changed

- Chat HTTP and WebSocket paths commit the user message before local LLM inference and commit the assistant message/audit afterwards. This prevents a long Ollama generation from holding a SQLite write transaction and causing `database is locked` on a second message.

#### Verified

- Initial readiness diagnostic: 6 blockers; no packages installed, models downloaded, microphones opened, or audio evaluated at that stage.
- Targeted wake/config/health tests: **14 passed, 1 warning in 6.87s**; full backend/runtime suite: **92 passed, 1 warning in 22.65s**. From `frontend/`, `npm.cmd run typecheck` was clean and `npm.cmd run build` succeeded with 11 static pages.
- Live concurrency check: two simultaneous real `qwen3:4b` chats returned HTTP 200 after the SQLite lock fix.

#### Known limitations

- No `hey nai` model, positive/negative audio set, activation test, or false-alarm measurement exists; `onnxruntime` was unavailable to the Python 3.15 backend at this stage. Phase 6 remains BLOCKED; no confidence, latency, or activation figure is claimed.

### Phase 11 — Nigerian languages (discovery and local smoke complete; acceptance failed)

#### Added

- Allow-listed model catalogue and secure manager with pinned revisions, exact HTTPS sources, SHA-256 checks, progress, disk/limit ceilings, atomic writes, removal controls, and an isolated no-shell load/unload runner.
- Operator CLI `scripts/manage_models.py` and audited runtime probe `scripts/model_runtime.py`; no HTTP install endpoint exists.
- Repeatable ASR evaluation harness `scripts/evaluate_nigerian_asr.py` with published-sample hashes, WER/CER, RTF, resource snapshot, and honest `BLOCKED` reporting.
- Language catalogue and routing APIs (`/api/v1/languages`, `/api/v1/models`, `/api/v1/health/tts`) with explicit fallback reasons, unverified manual-selection markers, and metadata-only code-switch analysis.
- Per-language LLM routing from an existing Ollama tag map; Qwen3 remains the default baseline.
- Frontend language selector and route/status indicators in Chat and Settings.
- `docs/models/` discovery, comparison, evaluation, management, and NaijaVox reports; expanded `MODEL_REGISTRY.md`.

#### Changed

- `/api/v1/speech/transcribe` accepts an optional `language` form field and returns honest route metadata; no language identification is claimed.
- TTS remains isolated and non-generating; all TTS route statuses are `BLOCKED`.

#### Verified

- Backend/runtime tests: **83 passed, 1 warning in 14.74s**; from `frontend/`, `npm.cmd run typecheck` clean and `npm.cmd run build` succeeded with 11 static pages.
- NaijaVox files are `DOWNLOADED` with `FILE_INTEGRITY_VERIFIED` (weight SHA-256 matched; six unpinned files size- and observed-hash-checked) and all ten samples are `FILE_HASHES_VERIFIED`.
- Real local CPU smoke: `COMPLETED_SMOKE`, 10/10 samples, strict WER **0.7652**, normalised WER **0.7495**, RTF **5.23×–17.94×**, `torch.float16`, no blockers. Acceptance failed; no language route or capability status was promoted.
- Dependency pins resolved three real blockers and recorded in DEC-045: Transformers 5.24.1 could not import with the only Python 3.15 PyTorch wheel; v4.48.3 required protobuf; low-memory loading required accelerate.

### Phase 9 — Multi-user roles and sessions (completed)

#### Added

- Server-side admin bootstrap from `NAI_BOOTSTRAP_ADMIN_EMAILS`; no client-facing role assignment.
- `require_admin` dependency and role-restricted `GET /api/v1/admin/users` / `PATCH /api/v1/admin/users/{id}`.
- `GET /api/v1/auth/sessions` and `DELETE /api/v1/auth/sessions/{session_id}` with current-session protection.
- `/admin` page, role-gated header link that reacts to auth changes, and session management controls in `/settings`.
- `backend/tests/test_admin.py`, Phase 9 auth regression tests, and `reports/browser_phase9.json`.

#### Changed

- Explicit `Authorization: Bearer` tokens now take precedence over a stale session cookie in `extract_token()`.
- Administrators cannot modify their own account through the admin endpoint; doing so returns HTTP 409.
- Revoking a session is immediately effective; the revoked token returns HTTP 401 on subsequent requests.

#### Verified

- Backend/runtime tests: **58 passed, 1 warning in 12.24s**.
- `npm.cmd run typecheck` clean; `npm.cmd run build` succeeded with 11 static pages including `/admin`.
- Browser checks covered bootstrap role, role-gated link, user list, self-controls, role/access updates, non-admin 403, session list/revoke, revoked-token 401, and no final-flow console errors.
- Browser backend used `NAI_AI_PROVIDER=mock` and `NAI_STT_PROVIDER=mock`; no text or speech inference was under test.

#### Known limitations

- Admin bootstrapping depends on server environment configuration and registration/login with an exact listed email.
- Session listing shows creation/expiry/revocation metadata but no device names.

### Phase 8 — Allow-listed task execution (completed)

#### Added

- `nai-runtime/task_engine/tools.py` with an explicit five-tool allow-list: `clock`, `calculate`, `conversation.summary`, `reminder.create`, and `note.create`.
- Bounded AST arithmetic evaluation: no `eval`, arbitrary Python, shell commands, or unrestricted database access.
- `GET /api/v1/tasks/tools`, `GET /api/v1/tasks`, `POST /api/v1/tasks`, `POST /api/v1/tasks/{id}/confirm`, and `DELETE /api/v1/tasks/{id}`, all authenticated and scoped to the current user.
- Two-stage execution: read-only tools complete immediately; mutating tools are staged as pending `TaskRecord` rows and execute only after a separate `{"confirm": true}` request.
- `/tasks` page with tool selection, argument forms, explicit confirmation/cancel control, and per-user history.
- `backend/tests/test_tasks.py`, `nai-runtime/task_engine/tests/test_tools.py`, and `reports/browser_phase8.json`.

#### Changed

- Stored side-effect payloads are revalidated through the allow-list on confirmation and cleared after confirm or cancel; list responses never expose stored payloads or arguments.
- Each user is bounded to `NAI_TASK_MAX_PENDING` pending confirmations; failed confirmations are committed before the error is raised so tasks cannot remain stuck as `running`.
- Task audit records contain only tool name, status, confirmation requirement, target ID, and correlation metadata; no reminder/note content is audited.

#### Verified

- Backend/runtime tests: **54 passed, 1 warning in 9.54s**.
- `npm.cmd run typecheck` clean; `npm.cmd run build` succeeded with 10 static pages including `/tasks`.
- Browser checks covered the tool catalog, immediate calculation, staged reminder, cancel, explicit confirm, unauthenticated 401, second-user isolation, and no application console errors.
- Browser backend used `NAI_AI_PROVIDER=mock` and `NAI_STT_PROVIDER=mock`; no text or speech inference was under test.

#### Known limitations

- Tools must be invoked explicitly; no LLM-driven planner automatically selects tools from conversation text.
- The UI exposes one pending confirmation at a time; the backend still bounds each user to `NAI_TASK_MAX_PENDING` pending records.

### Phase 7 — Memory and retention controls (completed)

#### Added

- `GET/PATCH /api/v1/settings` with validated theme, memory-enable, and retention fields; `audio_storage_enabled` remains read-only false.
- `GET/POST /api/v1/memories`, `GET/PATCH/DELETE /api/v1/memories/{id}`, `POST /api/v1/memories/purge`, and `POST /api/v1/memories/clear`, all authenticated and scoped to the current user.
- Shared metadata-only audit helper with a sensitive-key deny-list; memory content never enters audit records.
- Per-user memory UI with enable/disable, retention save, add/list/inline-edit/delete, purge expired, and two-step clear-all confirmation.
- `backend/tests/test_memory.py` and `reports/browser_phase7.json`.

#### Changed

- First-use settings creation uses dialect-aware `ON CONFLICT DO NOTHING`, fixing a parallel-load `UNIQUE constraint failed: user_settings.user_id` race.
- Native `window.prompt()` and `window.confirm()` were replaced with an inline editor and two-step button confirmation for embedded-browser compatibility.
- Disabling memory blocks create/update but preserves read/delete/purge/clear so users can remove stored data.

#### Verified

- Backend/runtime tests: **43 passed, 1 warning in 7.32s**.
- `npm.cmd run typecheck` clean; `npm.cmd run build` succeeded with 9 static pages.
- Browser verification covered registration, parallel loads, retention save, create/edit/delete, disabled controls, purge, clear, unauthenticated 401, and second-user isolation.
- Browser backend used `NAI_AI_PROVIDER=mock` and `NAI_STT_PROVIDER=mock`; no inference was under test.

#### Known limitations

- No new DB migration was introduced; existing `Memory` and `UserSettings` columns were reused.
- No LLM-driven automatic memory extraction is claimed; memory entries are explicitly created or edited by the user.

### Phase 4 — Sesame readiness foundation (blocked)

#### Added

- `scripts/check_sesame_readiness.py` and `backend/tests/test_sesame_readiness.py` for a non-generating SESAME-02 diagnostic.
- `reports/sesame_readiness.json` recording the pinned checkout, missing CUDA, Python mismatch, HF access/cache state, isolated environment, and ffmpeg status.

#### Changed

- Sesame compatibility, model registry, task board, and feature registry now point to the executed readiness evidence instead of relying on narrative assumptions.

#### Verified

- Readiness script exit code 0 with `acceptance_ready=false`, `generation_enabled=false`, and 6 blockers.
- Backend/runtime tests: **35 passed, 1 warning in 7.21s** (first readiness run 5.40s).

#### Known limitations

- No Sesame dependencies were installed, no weights were downloaded, no official example ran, and no audio was generated. SESAME-02/03 remain blocked.

### Phase 3 — Speech Recognition (completed)

#### Added

- Verified whisper.cpp b5907 Windows CPU runtime installer `scripts/setup_whisper.ps1` with pinned runtime ZIP and GGML model SHA-256 digests; runtime and weights are git-ignored.
- `backend/app/services/stt/`: provider contract, RIFF/PCM WAV validation, whisper.cpp adapter, mock/disabled providers, factory, and cleanup-safe in-memory/temporary-file handling.
- `POST /api/v1/speech/transcribe` with authentication, rate limiting, MIME + declared-size/content validation, 30 s / 12 MB / concurrency-1 limits, queue timeout, correlation-aware audit metadata, and no raw-audio retention.
- `GET /api/v1/health/stt` plus frontend status panel showing the real provider, model, and availability.
- Browser recording controls: MediaRecorder → decode → 16 kHz mono PCM WAV, manual stop/cancel, editable transcript draft, and transcription timing/provider display.
- `scripts/evaluate_stt.py`, `fixtures/stt_eval.json`, `scripts/live_stt_check.py`, and JSON evidence in `reports/`.
- Dedicated runtime documentation in `nai-runtime/speech_to_text/README.md` and API/setup/environment documentation updates.

#### Changed

- Production now rejects `NAI_STT_PROVIDER=mock` and `NAI_STT_PROVIDER=none`; whisper.cpp is the only accepted production STT provider.
- Frontend footer now states that text and speech recognition are active while speech generation is not verified.
- STT fixture moved from ignored `tests/data/` to tracked `fixtures/` so evaluation evidence is reproducible.
- Truncated WAV uploads are rejected by validating the RIFF declared size, not just the file header and MIME type.

#### Verified

- Backend/runtime tests: **33 passed, 1 warning** (35 after Phase 4 readiness tests).
- `scripts/live_stt_check.py`: **11/11 passed** with real whisper.cpp + real Ollama; transcript `What is the capital of France?` produced the answer `The capital of France is Paris.`
- `scripts/evaluate_stt.py`: `base.en` WER 8.1% / RTF 0.592; `small.en` WER 8.94% / RTF 2.352 (8 locally synthesized en-US cases each).
- Browser pipeline with real backend: status, registration, synthetic stream through real MediaRecorder/WAV conversion, real transcription, editable draft, streamed Ollama answer, stop/cancel, no console errors.
- `npm.cmd run typecheck` clean; `npm.cmd run build` succeeded with 9 static pages.

#### Known limitations

- The embedded browser denied `getUserMedia` permission; physical microphone capture is not claimed. Synthetic local speech verified the remaining pipeline.
- Only two en-US `System.Speech` voices were available; accent and non-English coverage are not claimed.
- Sesame CSM remains unverified and non-generating; no audible answer is produced.

## 2026-11-24

### Sprint 2 — Live Local AI Integration (completed)

#### Added

- Windows Ollama installation/verification guide at `docs/development/OLLAMA.md`.
- `scripts/benchmark_ollama.py` for measured local inference benchmarking (TTFT, total time, tokens/s, RAM, CPU, GPU where available).
- `scripts/live_integration_check.py` for live backend + Ollama end-to-end checks.
- Explicit Ollama adapter handling for connection failures, timeouts, HTTP/JSON errors, and missing-model errors.
- Adapter tests for missing models, connection refusal, and timeouts; `psutil` dependency for resource sampling.
- Sprint 2 Sesame findings: native Hugging Face Transformers path and Apache-2.0 model card recorded in `docs/sesame/SESAME_COMPATIBILITY.md`.
- Verified Ollama v0.40.18 installation and `qwen3:4b` model pull; model metadata recorded in `MODEL_REGISTRY.md`.
- `NAI_OLLAMA_MAX_TOKENS` generation cap so thinking-capable models cannot occupy the CPU indefinitely.
- Benchmark records Qwen3 thinking characters separately from visible answer text.

#### Changed

- Ollama health check now requires an exact model tag when a tag is configured, avoiding false positives from unrelated tags of the same family.
- `docs/development/SETUP.md` now links to the dedicated Ollama guide.
- Benchmark caps raised to 512/512/1024 after discovering that smaller caps let Qwen3 reasoning consume the entire budget and leave an empty visible answer.
- Live check HTTP timeout raised from 300s to 900s for CPU-only inference; anonymous check now clears stale session cookies.
- Benchmark `/api/show` now uses POST, matching the Ollama API.

#### Verified

- Backend/runtime tests: **22 passed, 1 warning in 3.50s**.
- Live backend acceptance with `NAI_AI_PROVIDER=ollama`: **12/12 checks passed**.
- Measured `qwen3:4b` CPU inference: 8.57–8.68 tokens/s across three scenarios; see `TEST_REPORT.md`.
- Browser flow with the real provider: registration, streamed chat, history after reload, `/status` showing `ollama` / `qwen3:4b`, invalid-message handling, no console errors.
- Final `npm.cmd run build` → 9 static pages generated; backend/runtime tests remain 22 passed.

### Initial foundation (2026-11-24)

#### Added

- Initial repository structure and project tracking documents.
- Environment report at `docs/environment/ENVIRONMENT.md`.
- Official Sesame CSM repository checkout at `third_party/csm/`, pinned to commit `daed31e6d42cf71873999075de204fa37d2acec3`, with compatibility findings in `docs/sesame/SESAME_COMPATIBILITY.md`.
- `.env.example` and `frontend/.env.example` covering backend, database, provider, and future Sesame settings.
- Backend gateway: async SQLAlchemy models (9 initial tables), bcrypt password hashing, hashed revocable sessions, rate limiting, audit logging, health endpoints, auth endpoints, text chat, conversation history, WebSocket streaming, and request correlation IDs.
- AI service abstraction with an Ollama adapter and a deterministic offline mock provider.
- Runtime-neutral TTS contract plus a non-generating Sesame adapter with WAV validation, cleanup-safe temporary files, and text chunking.
- Next.js/TypeScript/Tailwind client with light/dark mode, auth, streaming chat, history sidebar, status and settings pages, and disabled voice placeholders.
- Docker/PostgreSQL deployment template and environment-check script.

#### Changed

- WebSocket chat accepts `content` from clients and maps it to the shared `message` schema.
- `SesameConfig.from_env()` uses instance defaults so slots dataclasses work correctly.

#### Verified

- Backend/runtime tests: 17 passed (`TEST_REPORT.md`).
- Frontend production build succeeded with Next.js 15.5.29.

### Known limitations (current)

- Real local LLM inference is verified on CPU only; GPU acceleration was unavailable on this host.
- Sesame CSM official example has not been run; no audio generation is claimed.
- Docker is unavailable, so container configuration is unverified.
