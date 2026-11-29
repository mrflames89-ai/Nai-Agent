# NAI — Roadmap

Phases are deliberately incremental. A phase is not complete until its acceptance criteria are verified and recorded in `TEST_REPORT.md`.

| Phase | Name | Dependencies | Acceptance criteria | Status |
| --- | --- | --- | --- | --- |
| 0 | Project Foundation | Hardware/tool inspection | Repo structure, docs, trackers, health endpoint, dev instructions | COMPLETED (verified 2026-11-24) |
| 1 | Local AI Foundation | Phase 0, Ollama | Typed message → local LLM response; streaming; measured latency | COMPLETED (verified with real Ollama 2026-11-24) |
| 2 | Web Application | Phase 1 | Register/login, dashboard, chat, history, settings, status; responsive dark/light UI | COMPLETED (desktop flows verified 2026-11-24; physical device/viewport matrix not measured) |
| 3 | Speech Recognition | Phase 2, Whisper.cpp | Spoken English transcribed and displayed; mic/silence failures handled | COMPLETED (verified 2026-11-25; embedded-browser OS mic permission not granted) |
| 4 | Sesame Speech Generation | SESAME-01…03 complete | Official example runs; adapter returns audio; backend serves audio; playback controls | BLOCKED (readiness diagnostic executed; 6 blockers; no audio generated) |
| 5 | Complete Voice Pipeline | Phases 3 + 4 | Mic → STT → LLM → Sesame → audible answer | BLOCKED (Sesame generation unverified) |
| 6 | Wake Word | Phase 5, openWakeWord | "Hey NAI" activation tested; false activations measured | BLOCKED (discovery and fail-closed interfaces complete; no runtime/model/audio evidence) |
| 7 | Memory | Phases 1 + 2 | Per-user memory store/retrieve, permissions, retention controls | COMPLETED (verified 2026-11-25) |
| 8 | Task Execution | Phase 7 | Allow-listed tools only; confirmation for sensitive actions | COMPLETED (verified 2026-11-25) |
| 9 | Multi-User | Phase 2 | Roles, isolation tests, session protection | COMPLETED (verified 2026-11-25) |
| 10 | Performance | Phase 5 | Queue, concurrency limits, load tests, resource monitoring | COMPLETED (bounded real-provider probe recorded 2026-11-29; production capacity/SLA not claimed) |
| 11 | Nigerian Languages | Phase 5 | Independent STT/NLU/TTS evaluation per language | IN PROGRESS — discovery, secure manager, and real 10-sample smoke complete; smoke failed WER/latency acceptance; English baseline preserved; TTS blocked |
| 12 | IoT and Robotics | Phase 10, device security | MQTT/ESP32, authz, command history, emergency stop | BACKLOG |

Phase 3 acceptance used locally synthesized English speech through the real browser recording pipeline, authenticated upload, whisper.cpp, and Ollama. The embedded browser denied `getUserMedia` permission, so physical microphone capture remains a documented tool limitation rather than a claimed verification. See `TEST_REPORT.md` and `reports/browser_phase3.json`.

Phase 7 acceptance used authenticated per-user settings and memory endpoints, retention filtering/purge/clear, disabled-write controls, cross-user isolation, metadata-only audits, 43 passing backend/runtime tests, frontend typecheck/build, and browser verification with mock providers. The mock configuration was used only because no inference was under test; it is not real-provider evidence. See `TEST_REPORT.md` and `reports/browser_phase7.json`.

Phase 8 acceptance used an explicit runtime allow-list, bounded arithmetic evaluation, immediate read-only tools, staged side effects with separate authenticated confirmation, cancellation, ownership isolation, bounded pending records, metadata-only audits, 54 passing backend/runtime tests, frontend typecheck/build, and browser verification with mock providers. No LLM planner selected tools, and no text or speech inference was under test; the mock configuration is not real-provider evidence. See `TEST_REPORT.md` and `reports/browser_phase8.json`.

Phase 9 acceptance used server-side admin bootstrap, role-restricted user listing/updating, self-modification protection, session listing/revocation with current-session protection, 58 passing backend/runtime tests, frontend typecheck/build, and browser verification with mock providers. Explicit `Authorization: Bearer` tokens now take precedence over a stale session cookie. No text or speech inference was under test; the mock configuration is not real-provider evidence. See `TEST_REPORT.md` and `reports/browser_phase9.json`.

Phase 11 is being executed discovery-first. Existing models are evaluated
before any installation, and no model card score is adopted as a local result.
`MODEL_REGISTRY.md`, `docs/models/`, and `reports/naijavox_evaluation.json` are
the evidence trail. The NaijaVox-2.0 candidate completed a local CPU smoke on
ten publisher samples (`COMPLETED_SMOKE`) but failed acceptance: strict WER
0.7652 and RTF 5.23×–17.94×. The phase cannot be marked COMPLETED until
per-language acceptance sets, latency/resource targets, and TTS audio evidence
exist; the current status is therefore intentionally conservative.

Phase 6 is discovery-first. `docs/wake_word/WAKE_WORD_DISCOVERY.md` records the
official openWakeWord findings: no `hey nai` pretrained model and English-only
CC BY-NC-SA 4.0 pretrained weights. The Python 3.15 backend has no `onnxruntime`
wheel, so a fail-closed service contract, configuration, health endpoints,
and a metadata-only WAV evaluation API were added. An isolated Python 3.11.9
runtime with pinned `onnxruntime==1.32.0` and an evidence-first evaluator now
exist, but no detection was run and no model was downloaded. See
`reports/wake_word_readiness.json` (4 capability blockers) and
`docs/wake_word/WAKE_WORD_EVALUATION.md`.

## Dedicated Sesame track

| ID | Milestone | Acceptance | Status |
| --- | --- | --- | --- |
| SESAME-01 | Repository setup | Official repo cloned, commit recorded, licence and requirements reviewed | COMPLETED |
| SESAME-02 | Environment setup | Isolated env, dependency compatibility documented, Windows issues recorded | BLOCKED (readiness diagnostic recorded 6 blockers) |
| SESAME-03 | Standalone testing | Official example runs; latency/RAM/GPU recorded | NOT STARTED |
| SESAME-04 | NAI adapter | Clean interface around actual Sesame API; unit tests | BLOCKED (non-generating contract exists; real adapter requires SESAME-03) |
| SESAME-05 | Backend integration | Internal audio endpoint, timeouts, cleanup, correlation IDs | BACKLOG (depends on SESAME-03/04) |
| SESAME-06 | Frontend integration | Play/pause/stop/replay/status, no fake audio | BACKLOG (depends on SESAME-03/04/05) |
| SESAME-07 | Performance evaluation | TTFA, generation time, RAM/GPU/CPU, concurrency | NOT STARTED |

See [`docs/sesame/SESAME_COMPATIBILITY.md`](docs/sesame/SESAME_COMPATIBILITY.md) for findings.
