# NAI — Task Board

Status values: BACKLOG · TODO · IN PROGRESS · IN REVIEW · TESTING · BLOCKED · COMPLETED

| ID | Task | Assignee | Priority | Phase | Status | Dependencies | Acceptance criteria |
| --- | --- | --- | --- | --- | --- | --- | --- |
| NAI-001 | Inspect hardware and installed tools | AI agent | High | 0 | COMPLETED | — | CPU/RAM/GPU/tool versions recorded in `docs/environment/ENVIRONMENT.md` |
| NAI-002 | Create repository structure and trackers | AI agent | High | 0 | COMPLETED | NAI-001 | Directories and tracking docs present |
| NAI-003 | Clone and inspect Sesame CSM repo | AI agent | Medium | 4 | COMPLETED | NAI-001 | Commit, licence, requirements and OS notes documented |
| NAI-004 | Backend health endpoint | AI agent | High | 0 | COMPLETED | NAI-002 | `GET /api/v1/health` returns structured status; test passes |
| NAI-005 | Database models and migrations baseline | AI agent | High | 0/9 | COMPLETED | NAI-002 | 9 initial tables defined; ownership fields; no plaintext passwords |
| NAI-006 | Registration, login, logout, session auth | AI agent | High | 9 | COMPLETED | NAI-005 | Hashed passwords, hashed session tokens, isolated tests pass |
| NAI-007 | AI service abstraction + Ollama adapter + mock provider | AI agent | High | 1 | COMPLETED | NAI-004 | Provider switch works; streaming implemented; tests pass |
| NAI-008 | Text conversation endpoint and persistence | AI agent | High | 1 | COMPLETED | NAI-005, NAI-007 | Auth user sends message and gets stored local response |
| NAI-009 | Frontend foundation (Next.js, TypeScript, Tailwind, themes) | AI agent | High | 2 | COMPLETED | NAI-002 | `npm run build` succeeds |
| NAI-010 | Frontend chat with WebSocket streaming | AI agent | High | 1/2 | COMPLETED | NAI-008, NAI-009 | Browser streaming verified against live Ollama-backed backend |
| NAI-011 | Automated tests and verification report | AI agent | High | 0/1/3/4/7/8/9 | COMPLETED | NAI-004…010, NAI-025…030, NAI-031…040 | 58 backend/runtime tests pass; results recorded in `TEST_REPORT.md` |
| NAI-012 | Install Ollama and benchmark Qwen3 4B | AI agent | High | 1/2 | COMPLETED | — | Ollama v0.40.18 installed; `qwen3:4b` pulled; measured latency/tokens/s in `reports/ollama_benchmark.json` |
| NAI-022 | Harden Ollama adapter error handling | AI agent | High | 2 | COMPLETED | NAI-007 | Connection/timeout/model-missing errors explicit; tests pass |
| NAI-023 | Live backend + Ollama end-to-end check | AI agent | High | 2 | COMPLETED | NAI-012 | `scripts/live_integration_check.py` passes 12/12 with `NAI_AI_PROVIDER=ollama` |
| NAI-024 | Live frontend verification | AI agent | Medium | 2 | COMPLETED | NAI-012, NAI-023 | Registration, streaming chat, history, status, and invalid-message handling checked in browser with real provider |
| NAI-025 | Install verified whisper.cpp runtime and English models | AI agent | High | 3 | COMPLETED | NAI-002 | `scripts/setup_whisper.ps1` verifies runtime/model SHA-256; local CLI health passes |
| NAI-026 | STT abstraction, WAV validation, authenticated endpoint | AI agent | High | 3 | COMPLETED | NAI-025 | Real transcription, auth, 401/413/415/422/429/503 paths, concurrency cap and no raw-audio retention verified |
| NAI-027 | Browser recording, WAV conversion, editable transcript | AI agent | High | 3 | COMPLETED | NAI-026 | MediaRecorder → 16 kHz mono PCM WAV → backend verified with synthetic stream; physical mic permission blocked in embedded browser |
| NAI-028 | STT quality/latency evaluation harness | AI agent | Medium | 3 | COMPLETED | NAI-025, NAI-026 | `scripts/evaluate_stt.py` records WER/RTF/CPU/RAM for base.en and small.en without fabricated results |
| NAI-029 | Live STT → Ollama chain and browser evidence | AI agent | High | 3 | COMPLETED | NAI-026, NAI-027, NAI-012 | `scripts/live_stt_check.py` passes 11/11; `reports/browser_phase3.json` records real backend flows and limitations |
| NAI-030 | Non-generating Sesame readiness diagnostic | AI agent | Medium | 4 | COMPLETED | NAI-003 | `scripts/check_sesame_readiness.py` records blockers without installing dependencies, downloading weights, or generating audio |
| NAI-013 | Sesame environment compatibility proof | Team | Medium | 4 | BLOCKED | CUDA GPU or approved CPU plan | Official example runs successfully; 6 blockers recorded in `reports/sesame_readiness.json` |
| NAI-014 | Sesame NAI adapter interface | Team | Medium | 4 | BLOCKED | SESAME-03 | Non-generating contract exists; real `generate_speech` requires the official example to pass |
| NAI-015 | Whisper.cpp speech recognition | Team | — | 3 | COMPLETED | Phase 2 | English transcription acceptance met; see NAI-025…029 |
| NAI-016 | Wake word "Hey NAI" | Team | — | 6 | BLOCKED | Phase 5, NAI-045, NAI-046, NAI-048 | Activation and false-activation measurements not run; 4 capability blockers in `reports/wake_word_readiness.json` |
| NAI-031 | User settings API and secure defaults | AI agent | High | 7 | COMPLETED | Phase 2 | Authenticated GET/PATCH settings; read-only audio-storage flag; validated retention; concurrent first-use bootstrap |
| NAI-032 | Per-user memory API and retention service | AI agent | High | 7 | COMPLETED | NAI-031 | CRUD, ownership 404s, source-message validation, retention filtering, purge/clear, metadata-only audits |
| NAI-033 | Memory settings and management UI | AI agent | High | 7 | COMPLETED | NAI-031, NAI-032 | Enable/disable, retention save, add/list/inline-edit/delete, purge, two-step clear |
| NAI-034 | Phase 7 browser and automated verification | AI agent | High | 7 | COMPLETED | NAI-031…033 | 43 backend/runtime tests; typecheck/build; `reports/browser_phase7.json` |
| NAI-017 | Memory and retention controls | Team | — | 7 | COMPLETED | Phase 2 | User-controlled memory operations verified; see NAI-031…034 |
| NAI-018 | Allow-listed task engine | Team | — | 8 | COMPLETED | Phase 7 | Five explicit tools; bounded AST arithmetic; staged confirmation; no unrestricted command execution. See NAI-035…037 |
| NAI-035 | Runtime tool allow-list and validator | AI agent | High | 8 | COMPLETED | NAI-018 | Unknown tools/arguments rejected; bounded AST evaluator; runtime-neutral tests pass |
| NAI-036 | Authenticated task API and confirmation service | AI agent | High | 8 | COMPLETED | NAI-035 | Tools/list/create/confirm/cancel; ownership 404s; pending bounds; payload revalidation/clearing; metadata-only audits |
| NAI-037 | Task UI and Phase 8 verification | AI agent | High | 8 | COMPLETED | NAI-035, NAI-036 | `/tasks` page; typecheck/build; browser evidence with explicit mock-provider disclosure in `reports/browser_phase8.json` |
| NAI-038 | Admin roles and bootstrap | AI agent | High | 9 | COMPLETED | NAI-006 | Server-only bootstrap from `NAI_BOOTSTRAP_ADMIN_EMAILS`; `require_admin`; self-modification 409; role enforcement tests |
| NAI-039 | Session listing and revocation | AI agent | High | 9 | COMPLETED | NAI-038 | `GET/DELETE /api/v1/auth/sessions`; current session protected; revoked token returns 401 |
| NAI-040 | Admin UI and Phase 9 verification | AI agent | High | 9 | COMPLETED | NAI-038, NAI-039 | `/admin` page, role-gated header link, settings session controls, 58 tests, typecheck/build, `reports/browser_phase9.json` |
| NAI-019 | Load/concurrency testing | Team | — | 10 | COMPLETED | Phase 5, NAI-053 | `scripts/live_load_check.py`: real-provider preflight, 6/6 Ollama chats at concurrency 3, 204 psutil samples, 6/6 acceptance checks; `reports/live_load_check.json`; bounded CPU probe, not an SLA |
| NAI-041 | Phase 11 model discovery and comparison | AI agent | High | 11 | COMPLETED | Phase 5 | Primary-source discovery with licences, gaps, and explicit rejections in `docs/models/` |
| NAI-042 | Allow-listed secure model manager and CLI | AI agent | High | 11 | COMPLETED | NAI-041 | Pinned URL/SHA-256 plan, progress, disk/limit checks, removal, isolated no-shell load/unload, manager tests |
| NAI-043 | Language routing and honest status APIs | AI agent | High | 11 | COMPLETED | NAI-042 | `/languages`, `/models`, `/health/tts`, metadata-only code-switch analysis, 83 backend/runtime tests |
| NAI-044 | NaijaVox-2.0 local evaluation | AI agent | High | 11 | COMPLETED | NAI-042 | Real isolated CPU smoke on 10 hashed samples: strict WER 0.7652, RTF 5.23×–17.94×, acceptance failed; `reports/naijavox_evaluation.json` |
| NAI-045 | Wake word discovery and readiness evidence | AI agent | High | 6 | COMPLETED | NAI-016 | Primary-source discovery, wheel metadata, licence/runtime blockers, and an initial `reports/wake_word_readiness.json` with 6 blockers (now 4 capability blockers after NAI-048) |
| NAI-046 | Wake-word contract, status, and metadata-only evaluation API | AI agent | High | 6 | COMPLETED | NAI-045 | Disabled/fail-closed providers, config and health exposure, authenticated WAV validation, metadata-only audit, tests |
| NAI-047 | Fix SQLite lock during long local chat generation | AI agent | High | 1/2 | COMPLETED | NAI-010 | Commit user message before inference; two concurrent real Ollama chats returned HTTP 200 |
| NAI-048 | Isolated wake-word runtime setup and runtime-aware readiness probe | AI agent | High | 6 | COMPLETED | NAI-045 | `scripts/setup_wakeword.ps1` pins Python 3.11.9/numpy 1.26.4/onnxruntime 1.32.0/openwakeword 0.6.0; readiness probe imports packages and now reports 4 capability blockers with no model download |
| NAI-049 | Evidence-first local wake-word evaluator | AI agent | High | 6 | COMPLETED | NAI-048 | `scripts/evaluate_wake_word.py` verifies pinned model SHA-256, validates WAVs, measures activation/false-alarm/latency, writes `capability_claimed=false`, and fails closed on missing inputs; fail-path evidence in `reports/wake_word_evaluation.json` |
| NAI-050 | Phase 6 browser status disclosure and SQLAlchemy environment fix | AI agent | Medium | 6 | COMPLETED | NAI-046 | Status page shows `DISABLED`/`Unavailable`, four health endpoints 200, no console errors (`reports/browser_phase6.json`); pure-Python SQLAlchemy 2.0.58 restores backend startup after application-control block |
| NAI-051 | One-command local deployment launcher and browser verification | AI agent | High | 0/1/2 | COMPLETED | NAI-012, NAI-023, NAI-040 | `scripts/start_local.cmd` starts loopback backend/frontend with real providers, `-Status`/`-Stop` work, full process trees stop cleanly, live integration 12/12 with `qwen3:4b`, browser health 200 with no console errors (`reports/browser_deployment.json`); STT honestly unavailable under host Smart App Control |
| NAI-052 | Sesame CUDA deployment infrastructure and fail-closed gate | AI agent | High | 4 | COMPLETED | NAI-003, NAI-030 | Isolated Python 3.10/CUDA setup, local evidence evaluator, loopback service, backend HTTP adapter, authenticated TTS endpoint, 153 tests; documented in `docs/sesame/SESAME_DEPLOYMENT.md`; SESAME-02/03 still BLOCKED on this host |
| NAI-053 | Phase 10 settings validation and claimed-path test coverage | AI agent | Medium | 10 | COMPLETED | NAI-019 | All 20 positive runtime limits validated; real 429/503 and pending-cap tests; full suite 153 passed |
| NAI-020 | Nigerian language evaluation | Team | — | 11 | IN PROGRESS | Phase 5, NAI-044 | Smoke recorded but acceptance gates remain open; English baseline preserved, TTS blocked |
| NAI-021 | IoT/robotics integration layer | Team | — | 12 | BACKLOG | Phase 10 | Device auth and emergency stop |

## Notes

- "IN PROGRESS" tasks are not claimed as working until tests pass.
- Sesame tasks remain isolated from application code; see `third_party/csm/` and `nai-runtime/text_to_speech/sesame/`.
- Phase 3 physical microphone permission could not be granted by the embedded browser; synthetic local speech through the real recording pipeline is documented in `reports/browser_phase3.json`.
- Phase 7 browser verification used mock AI/STT providers because no inference was under test; see `reports/browser_phase7.json`.
- Phase 8 browser verification used mock AI/STT providers for the same reason; no LLM planner was active and no text or speech inference was under test. See `reports/browser_phase8.json`.
- Phase 9 browser verification used mock AI/STT providers because role and session controls do not perform inference. See `reports/browser_phase9.json`.
- Phase 11 model management is operator-driven via CLI; the HTTP API never installs models. A downloaded file is not a verified capability. See `docs/models/MODEL_MANAGEMENT.md`.
- Phase 11 language routing uses no language identifier: `auto` falls back to the configured English route and manual selections are labelled unverified.
- Local deployment uses real providers only; speech recognition is `unavailable` because host Smart App Control blocks unsigned `ggml-base.dll` (non-admin session). Text chat is verified live; no STT capability is claimed in this state.
- Phase 6 interfaces, isolated runtime, evaluation script, and status disclosure are implemented, but no pinned `hey nai` model, positive/negative real-audio set, activation test, or false-alarm measurement exists. The phase remains BLOCKED with 4 capability blockers.
- The wake-word runtime is deliberately isolated from the Python 3.15 backend. Setup installs packages only and downloads no model; a synthetic clip can only be a smoke test, never acceptance evidence.
