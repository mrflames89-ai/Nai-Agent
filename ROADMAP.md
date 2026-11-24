# NAI — Roadmap

Phases are deliberately incremental. A phase is not complete until its acceptance criteria are verified and recorded in `TEST_REPORT.md`.

| Phase | Name | Dependencies | Acceptance criteria | Status |
| --- | --- | --- | --- | --- |
| 0 | Project Foundation | Hardware/tool inspection | Repo structure, docs, trackers, health endpoint, dev instructions | COMPLETED (verified 2026-11-24) |
| 1 | Local AI Foundation | Phase 0, Ollama | Typed message → local LLM response; streaming; measured latency | PARTIAL (mock provider verified; Ollama acceptance blocked) |
| 2 | Web Application | Phase 1 | Register/login, dashboard, chat, history, settings, status; responsive dark/light UI | PARTIAL (foundation built; voice placeholders remain by design) |
| 3 | Speech Recognition | Phase 2, Whisper.cpp | Spoken English transcribed and displayed; mic/silence failures handled | BACKLOG |
| 4 | Sesame Speech Generation | SESAME-01…03 complete | Official example runs; adapter returns audio; backend serves audio; playback controls | BLOCKED (hardware/model access) |
| 5 | Complete Voice Pipeline | Phases 3 + 4 | Mic → STT → LLM → Sesame → audible answer | BACKLOG |
| 6 | Wake Word | Phase 5, openWakeWord | "Hey NAI" activation tested; false activations measured | BACKLOG |
| 7 | Memory | Phases 1 + 2 | Per-user memory store/retrieve, permissions, retention controls | BACKLOG |
| 8 | Task Execution | Phase 7 | Allow-listed tools only; confirmation for sensitive actions | BACKLOG |
| 9 | Multi-User | Phase 2 | Roles, isolation tests, session protection | PARTIAL (auth foundation in Sprint 1) |
| 10 | Performance | Phase 5 | Queue, concurrency limits, load tests, resource monitoring | BACKLOG |
| 11 | Nigerian Languages | Phase 5 | Independent STT/NLU/TTS evaluation per language | BACKLOG |
| 12 | IoT and Robotics | Phase 10, device security | MQTT/ESP32, authz, command history, emergency stop | BACKLOG |

## Dedicated Sesame track

| ID | Milestone | Acceptance | Status |
| --- | --- | --- | --- |
| SESAME-01 | Repository setup | Official repo cloned, commit recorded, licence and requirements reviewed | COMPLETED |
| SESAME-02 | Environment setup | Isolated env, dependency compatibility documented, Windows issues recorded | BLOCKED (Python/CUDA mismatch) |
| SESAME-03 | Standalone testing | Official example runs; latency/RAM/GPU recorded | NOT STARTED |
| SESAME-04 | NAI adapter | Clean interface around actual Sesame API; unit tests | NOT STARTED |
| SESAME-05 | Backend integration | Internal audio endpoint, timeouts, cleanup, correlation IDs | NOT STARTED |
| SESAME-06 | Frontend integration | Play/pause/stop/replay/status, no fake audio | NOT STARTED |
| SESAME-07 | Performance evaluation | TTFA, generation time, RAM/GPU/CPU, concurrency | NOT STARTED |

See [`docs/sesame/SESAME_COMPATIBILITY.md`](docs/sesame/SESAME_COMPATIBILITY.md) for findings.
