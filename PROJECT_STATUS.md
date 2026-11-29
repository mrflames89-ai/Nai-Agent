# NAI — Project Status

_Last updated: 2026-11-27 after real-provider local deployment, launcher lifecycle verification, and a fresh 12/12 live Ollama integration run._

## Current phase

**Phase 0 — Project Foundation (COMPLETED)**

**Sprint 1 — Text-based local AI assistant (COMPLETED with mock provider)**

**Sprint 2 — Live Local AI Integration (COMPLETED — verified with real Ollama inference)**

**Phase 3 — Speech Recognition (COMPLETED — verified with local whisper.cpp and real Ollama)**

**Phase 4 — Sesame Speech Generation (BLOCKED — non-generating readiness diagnostic completed)**

**Phase 6 — Wake Word (BLOCKED — discovery, isolated runtime, fail-closed interfaces, and evaluation tooling complete; no activation evidence)**

**Phase 7 — Memory (COMPLETED — verified with authenticated per-user APIs, retention controls, and browser evidence)**

**Phase 8 — Task Execution (COMPLETED — verified with an explicit allow-list, staged confirmation, and browser evidence)**

**Phase 9 — Multi-User (COMPLETED — verified with role-gated admin controls and session revocation)**

## Current milestone

Phase 9 multi-user controls are implemented and accepted: server-side admin bootstrap, role-gated user listing/updating, self-modification protection, session listing/revocation, current-session protection, explicit Bearer-token precedence over a stale cookie, 58 passing backend/runtime tests, frontend typecheck/build, and browser verification with mock providers. No inference was under test; the mock configuration is recorded in `reports/browser_phase9.json`. Earlier Phase 7, Phase 8, and Phase 3 acceptances remain valid with their documented limitations.

## Local deployment (ready for manual testing)

`.\scripts\start_local.cmd` starts the backend (`127.0.0.1:8000`, real `ollama` + `whisper_cpp` providers) and web client (`127.0.0.1:3000`), prints live health, and supports `-Status` and `-Stop`. Open `http://127.0.0.1:3000` and register an account. Text chat with `qwen3:4b` is verified live; speech recognition reports `unavailable` because this host's Smart App Control blocks the unsigned whisper.cpp DLL, and no TTS or wake-word capability is claimed. On a CUDA laptop, the optional Sesame path is `scripts/setup_sesame.ps1` → `scripts/evaluate_sesame.py` → `scripts/start_sesame.cmd` → `NAI_TTS_PROVIDER=sesame`; it remains gated until real local audio evidence is produced. See `reports/browser_deployment.json`, `docs/sesame/SESAME_DEPLOYMENT.md`, and `TEST_REPORT.md`.

## Completed

- Hardware, OS, GPU, and tool inspection recorded in `docs/environment/ENVIRONMENT.md`.
- Repository structure, environment templates, and all tracking documents created.
- Official Sesame CSM repository cloned to `third_party/csm/` at pinned commit `daed31e6d42cf71873999075de204fa37d2acec3`; README, requirements, licence, Windows/CUDA constraints, and the alternative Hugging Face Transformers path documented.
- Backend: configuration, async SQLAlchemy models for all 9 initial tables, bcrypt passwords, hashed revocable sessions, rate limiting, audit logging, health endpoints, registration/login/logout, chat persistence, conversation history, WebSocket streaming, and request correlation IDs.
- AI service abstraction with Ollama adapter and deterministic offline mock provider (tests only; production rejects mock).
- Sprint 2: Ollama adapter hardened with explicit connection, timeout, HTTP, JSON, and missing-model errors; health check requires an exact tag; measured CPU benchmark and live end-to-end check added.
- Phase 3: verified whisper.cpp b5907 runtime plus `base.en` and `small.en` models installed via `scripts/setup_whisper.ps1`; binaries/weights git-ignored.
- Phase 3: STT service contract, RIFF/WAV header + MIME + duration/size validation, whisper.cpp adapter, mock/disabled providers, factory, authenticated endpoint, health endpoint, lifecycle, queue semaphore, cleanup, and metadata-only audit records.
- Phase 3: browser recording controls, MediaRecorder → 16 kHz mono PCM WAV conversion, authenticated transcription request, editable draft, stop/cancel, and status panel with real STT provider/model.
- Phase 3: reproducible evaluation and live acceptance scripts with JSON evidence in `reports/`.
- Runtime-neutral TTS interface plus non-generating Sesame adapter with WAV/cleanup helpers and chunking.
- Frontend: Next.js/TypeScript/Tailwind app with light/dark mode, landing page, auth forms, streaming chat, history sidebar, status page, and settings page.
- Ollama v0.40.18 installed from the verified signed installer; `qwen3:4b` pulled and verified (ID `359d7dd4bcda`, 2.5 GB, Q4_K_M, Apache-2.0).
- Phase 4: non-generating readiness diagnostic (`scripts/check_sesame_readiness.py`) records six concrete blockers in `reports/sesame_readiness.json`; no dependencies, weights, example run, or audio are claimed.
- Phase 7: settings and memory APIs, per-user ownership, retention controls, metadata-only audits, and management UI; browser evidence in `reports/browser_phase7.json`.
- Phase 8: runtime tool allow-list, bounded arithmetic, authenticated task APIs with staged confirmation/cancel, per-user task history, metadata-only audits, `/tasks` UI, and browser evidence in `reports/browser_phase8.json`.
- Phase 9: admin bootstrap, `require_admin`, `/admin` user role/access controls, session list/revoke endpoints, `/settings` session management, role-gated header link, and browser evidence in `reports/browser_phase9.json`.
- Phase 11: primary-source discovery and comparison for all five target varieties; allow-listed model catalogue and manager; operator CLI with progress, hash checks, disk/limit checks, removal, and isolated no-shell load/unload; language/route APIs; real NaijaVox CPU smoke (`COMPLETED_SMOKE`, 10 samples, strict WER 0.7652, RTF 5.23×–17.94×, acceptance failed); `83 passed` backend/runtime tests. See `docs/models/` and `reports/naijavox_evaluation.json`.
- Phase 6: discovery-first wake-word contract with disabled/fail-closed providers, configuration and health exposure, authenticated metadata-only WAV evaluation API, and honest docs. An isolated Python 3.11.9 runtime (`.venv-wakeword/`) pins `numpy==1.26.4`/`onnxruntime==1.32.0`/`openwakeword==0.6.0`; the runtime-aware readiness diagnostic now reports **4** capability blockers. The local evaluator requires a pinned model hash and real positive/negative WAVs and fails closed. No detector, model, audio, activation, or false-alarm result is claimed. See `docs/wake_word/WAKE_WORD_DISCOVERY.md`, `docs/wake_word/WAKE_WORD_EVALUATION.md`, and `reports/wake_word_readiness.json`.
- Live chat reliability: user messages are committed before local LLM generation so a second request cannot hit a SQLite `database is locked` error; two concurrent real Ollama chats passed.
- Phase 4 infrastructure: isolated Python 3.10/CUDA setup, real-audio evidence gate, loopback-only Sesame service, backend HTTP adapter, and authenticated `/api/v1/tts/synthesize`; documented for a teammate's CUDA laptop in `docs/sesame/SESAME_DEPLOYMENT.md`. Generation remains fail-closed until real evidence exists.
- Phase 10 coverage fixes: validated all positive runtime limits and added real tests for STT 429/503 and pending-task cap paths that were previously claimed without tests.
- NAI-019 bounded live load probe: `scripts/live_load_check.py` confirmed real `ollama` / `qwen3:4b`, completed 6/6 authenticated chats at concurrency 3 with 204 psutil samples and 6/6 acceptance checks; `reports/live_load_check.json`. CPU-only result, not an SLA.
- Tests: **153 passed, 1 warning in 21.00s**; from `frontend/`, Next.js typecheck clean and production build succeeded with 11 static pages. See `TEST_REPORT.md`.
- Local deployment: one-command launcher with real providers, loopback binding, honest health output, and full process-tree shutdown; browser verification recorded in `reports/browser_deployment.json`. Stale footer claim about active speech recognition removed.

## In progress

- No Phase 11 work is pending: discovery, secure management, and the real local smoke are recorded. Acceptance gates remain open because measured WER and CPU latency are poor; no model-card score was adopted as a local result.
- Phase 6 interfaces, isolated runtime, and evaluation tooling are complete, but activation acceptance cannot start until a pinned `hey nai` model and real positive/negative audio are available. The remaining 4 blockers are capability blockers, not missing-package blockers.
- Sesame-controlled phases remain blocked.

## Pending

- Sesame standalone example run and resource measurement.
- Complete voice pipeline, wake word, automatic LLM-driven tool planning, Nigerian language integration, IoT/robotics, and higher-concurrency capacity testing beyond the bounded CPU probe.

## Blockers

1. **SESAME-02 readiness check reports 6 blockers.** No CUDA GPU, Python 3.15 vs recommended 3.10, no HF token/weights, no isolated Sesame environment, and no ffmpeg. The deployment infrastructure is now ready for a teammate's CUDA laptop (`docs/sesame/SESAME_DEPLOYMENT.md`), but it has not been executed here: this machine has Intel integrated graphics only. Generation stays fail-closed.
2. **Python 3.15 only.** Sesame pins older PyTorch/transformers and recommends Python 3.10. Compatibility is unverified.
3. **Hugging Face access not configured.** Weight availability for `sesame/csm-1b` was not tested; `meta-llama/Llama-3.2-1B` is gated.
4. **Embedded-browser microphone permission denied.** `getUserMedia({audio:true})` returned `NotAllowedError: Permission denied`; no permission-grant tool is available. The recording pipeline was verified with a synthetic local speech stream, not a physical mic.
5. **Accent coverage unavailable.** Only `Microsoft David Desktop` and `Microsoft Zira Desktop`, both en-US, are installed for fixture synthesis.
6. **Docker unavailable.** `docker-compose.yml` and Dockerfile are templates, not verified on this host.
7. **NaijaVox-2.0 smoke failed acceptance.** Local strict WER is 0.7652 over ten samples and CPU RTF is 5.23×–17.94×; the model is integrity-verified only, and no Nigerian-language ASR route is enabled.
8. **Wake word has no model or audio evidence.** The isolated Python 3.11 runtime is installed and imports cleanly, but openWakeWord has no `hey nai` model and pretrained weights are English-only/CC BY-NC-SA 4.0. Four capability blockers (provider `none`, no model, no activation test, no false-alarm measurement) are recorded in `reports/wake_word_readiness.json`. The backend's Python 3.15 still has no `onnxruntime` wheel, so detection stays fail-closed there by design.
9. **Host Smart App Control blocks live speech recognition.** Unsigned `third_party/whispercpp/bin/ggml-base.dll` is blocked (Code Integrity Events 3077/3033, `VerifiedAndReputablePolicyState=1`); `whisper-cli.exe --version` exits `-1058471934` and STT health reports `unavailable`. The session user is not an administrator, so the policy cannot be changed here. Text chat and all other completed phases remain testable; no live STT capability is claimed.

## Latest working build

- Backend/runtime tests: `.\.venv\Scripts\python.exe -m pytest backend/tests nai-runtime/text_to_speech/tests nai-runtime/task_engine/tests -q` → **153 passed, 1 warning in 21.00s**.
- Live backend checks: `scripts/live_integration_check.py` → **12/12 passed, `failed=0`** with `NAI_AI_PROVIDER=ollama`; re-run on 2026-11-27 against the deployed stack.
- Launcher lifecycle: `-Stop` killed both full service trees and a clean start re-established both listeners; status/health output matched the API and browser.
- Live STT checks: `scripts/live_stt_check.py` → **11/11 passed** with `NAI_STT_PROVIDER=whisper_cpp`.
- STT evaluation: `scripts/evaluate_stt.py --model base.en --model small.en` → base.en WER 8.1% / RTF 0.592; small.en WER 8.94% / RTF 2.352.
- Phase 11 local smoke: `scripts/evaluate_nigerian_asr.py` → `COMPLETED_SMOKE`, 10/10 hashed publisher samples, strict WER 0.7652, RTF 5.23×–17.94× on CPU float16; acceptance failed, no route promoted. See `reports/naijavox_evaluation.json`.
- Phase 6 readiness: `scripts/check_wake_word_readiness.py --python .venv-wakeword\Scripts\python.exe` → `acceptance_ready=False`, 4 capability blockers, packages imported at real versions (`onnxruntime=1.32.0`, `openwakeword=0.6.0`, `numpy=1.26.4`), no activation or false-alarm claim. Evaluator fail path: `measurement_complete=false blockers=1`. Targeted wake/config/health tests: 14 passed. Two concurrent live Ollama chats both returned HTTP 200 after the SQLite lock fix.
- Phase 6 browser verification: live Status page showed `DISABLED — Wake word detection is disabled; no activation has been tested.` and `Unavailable`; all four health endpoints returned 200 with no console errors (`reports/browser_phase6.json`).
- Local environment note: SQLAlchemy was moved from 2.1.9 to the pure-Python 2.0.58 wheel after Windows Application Control blocked the 2.1.9 compiled extension; full suite and live health passed afterwards.
- Frontend: `npm.cmd run typecheck` clean; `npm.cmd run build` succeeded with 11 static pages including `/admin` and `/tasks`.
- Browser flow against the live backend: status panel shows `whisper_cpp/base.en`; registration; real transcription; editable draft; streamed Ollama answer `Paris`; manual stop/cancel; no console errors.
- Phase 7 browser flow: settings retention save, memory create/inline-edit/delete, disabled-memory controls, purge, clear, unauthenticated 401, and second-user isolation.
- Phase 8 browser flow: tool catalog, immediate calculation, staged reminder, cancel, explicit confirm, unauthenticated 401, second-user isolation, and no application console errors.
- Phase 9 browser flow: bootstrap admin role, role-gated Admin link, user list, self-controls disabled, role/access updates, non-admin 403, session list/revoke, revoked token 401, and no final-flow console errors.
- Text chat responds end-to-end through the real local provider. Speech recognition was verified historically with real local whisper.cpp, but is `unavailable` in the current deployment because the host blocks the unsigned DLL; voice generation is intentionally disabled.

## Next milestone

Phase 11 evaluation is recorded honestly: the candidate completed a local CPU smoke but failed accuracy and latency acceptance, so no Nigerian-language route is enabled. Next steps are a larger licensed evaluation set, an accelerated runtime, and manual listening for tone/Pidgin code-switching. Keep Sesame CSM compatibility (SESAME-02/03) and the complete voice pipeline blocked until real audio generation is verified. Phase 6 is blocked until a pinned `hey nai` model and real positive/negative audio exist; the isolated runtime is ready but status endpoints must not be read as activation evidence. Phase 8 is accepted only for explicit allow-listed tools; no automatic LLM command execution is claimed. Phase 3 was not accepted on mock STT evidence; no speech generation claim is made.
