# NAI — Feature Registry

A UI element alone never marks a feature complete. Backend, frontend, tests, and documentation must all be accounted for.

| Feature | Phase | Backend | Frontend | Tests | Docs | Status |
| --- | --- | --- | --- | --- | --- | --- |
| Health/status API | 0 | Implemented | Status page implemented | Passing | API doc present | COMPLETED |
| Registration | 9 | Implemented | Auth form implemented | Passing | Setup doc present | COMPLETED |
| Login/logout/session | 9 | Implemented | Auth/settings implemented | Passing | Security doc present | COMPLETED |
| Text conversation (streaming) | 1 | Implemented | Chat page implemented | Backend/WebSocket and live browser checks passing | API doc present | COMPLETED |
| Conversation history | 2 | Implemented | Sidebar with load implemented | Isolation + retrieval passing | API doc present | COMPLETED |
| Settings | 2/7 | Authenticated user settings endpoint implemented | Profile/privacy page with retention and memory controls | Auth/settings tests passing | API doc present | COMPLETED |
| STT health | 3 | Implemented (`/api/v1/health/stt`) | Status panel shows provider/model/availability | Passing | API doc present | COMPLETED |
| Microphone capture | 3 | Authenticated WAV upload implemented | MediaRecorder → 16 kHz mono PCM WAV, stop/cancel controls | Browser pipeline passing with synthetic stream | Setup doc present | COMPLETED (physical OS mic permission not verified in embedded browser) |
| Whisper transcription | 3 | whisper.cpp adapter + mock for tests only | Editable transcript draft | 43 backend/runtime tests; 11/11 live checks | API/STT docs present | COMPLETED |
| Sesame readiness diagnostic | 4 | Check script records blockers; no model runtime touched | Playback disabled | Readiness tests passing | Compatibility doc + JSON report present | COMPLETED |
| Sesame speech generation | 4 | Adapter refuses unverified generation | Playback disabled | Adapter status test passing | Compatibility doc present | BLOCKED |
| Complete voice loop | 5 | STT + text chain implemented; no Sesame audio | Editable transcript + text answer; no audible answer | Live STT → Ollama checks passing | Docs present | BLOCKED (Sesame generation unverified) |
| Wake word | 6 | Disabled/fail-closed contract, config, `/health/wake-word`, authenticated metadata-only WAV evaluation API | Status panel reports unavailable/blocked state honestly | Phase 6 tests passing; readiness report has 6 blockers | Discovery, blockers, and acceptance gates documented | BLOCKED (no detector, model, activation, or false-alarm evidence) |
| Memory management | 7 | Authenticated CRUD, retention, purge/clear, ownership isolation, metadata-only audits | Enable/disable, retention save, add/list/inline-edit/delete, purge, two-step clear | Phase 7 tests passing; browser evidence with mock providers | API/security docs present | COMPLETED |
| Controlled task execution | 8 | Authenticated tools/list/create/confirm/cancel APIs; staged side effects; ownership isolation | `/tasks` page with allow-list, explicit confirmation, cancel, and history | Phase 8 tests passing; browser evidence with mock providers | API/security docs and runtime README present | COMPLETED |
| Admin roles and sessions | 9 | Server-side admin bootstrap, `require_admin`, role-gated user management, session list/revoke, current-session protection | `/admin` page, role-gated header link, session controls in Settings | Phase 9 tests passing; browser evidence with mock providers | API/security docs updated | COMPLETED |
| Language catalogue and honest route status | 11 | `/languages`, `/models`, `/health/tts`, admin model controls | Language selector and route/status indicators | Phase 11 tests passing | Model discovery/comparison/management docs present | COMPLETED (status disclosure only, not language capability) |
| Secure model management | 11 | Allow-listed catalogue, manager, CLI, isolated runner | Read-only status in Settings | Manager and API tests passing | `docs/models/MODEL_MANAGEMENT.md` present | COMPLETED (no model downloaded by this feature alone) |
| Nigerian languages | 11 | English STT evaluated; multilingual candidate smoke-tested locally | Language selection UI present | NaijaVox smoke completed (strict WER 0.7652, RTF 5.23×–17.94×) but acceptance failed; accent/language capability not verified | Limitations and failed acceptance documented in `reports/naijavox_evaluation.json` | IN PROGRESS (TTS blocked, LID blocked, ASR candidate rejected for production) |
| MQTT/device control | 12 | Not implemented | Not implemented | — | — | BACKLOG |

Phase 3 evidence: `reports/stt_evaluation.json`, `reports/live_stt.json`, `reports/browser_phase3.json`, and `TEST_REPORT.md`. Phase 7 evidence: `reports/browser_phase7.json` and `TEST_REPORT.md`. Phase 8 evidence: `reports/browser_phase8.json`, `backend/tests/test_tasks.py`, `nai-runtime/task_engine/tests/test_tools.py`, and `TEST_REPORT.md`. Phase 9 evidence: `reports/browser_phase9.json`, `backend/tests/test_admin.py`, `backend/tests/test_auth.py`, and `TEST_REPORT.md`; browser verification used mock AI/STT providers because no inference was under test. No raw audio, session token, model weight, database file, password, or synthetic memory/reminder/note content is included in the repository evidence. Phase 6 evidence: `docs/wake_word/WAKE_WORD_DISCOVERY.md`, `reports/wake_word_readiness.json`, and `backend/tests/test_wake_word.py`; it establishes blockers and fail-closed behaviour only, not wake-word activation.
