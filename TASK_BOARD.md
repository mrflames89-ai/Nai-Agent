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
| NAI-010 | Frontend chat with WebSocket streaming | AI agent | High | 1/2 | TESTING | NAI-008, NAI-009 | WebSocket backend tested; browser interaction against live server still to verify |
| NAI-011 | Automated tests and verification report | AI agent | High | 0/1 | COMPLETED | NAI-004…010 | 17 tests pass; results recorded in `TEST_REPORT.md` |
| NAI-012 | Install Ollama and benchmark Qwen3 4B | User/team | High | 1 | BLOCKED | Hardware decision | Ollama installed; model pulled; latency/RAM recorded |
| NAI-013 | Sesame environment compatibility proof | Team | Medium | 4 | BLOCKED | CUDA GPU or approved CPU plan | Official example runs successfully |
| NAI-014 | Sesame NAI adapter interface | Team | Medium | 4 | TODO | SESAME-03 | `generate_speech`, `check_health`, `get_capabilities` implemented |
| NAI-015 | Whisper.cpp speech recognition | Team | — | 3 | BACKLOG | Phase 2 | English transcription acceptance met |
| NAI-016 | Wake word "Hey NAI" | Team | — | 6 | BACKLOG | Phase 5 | Activation and false-activation measurements |
| NAI-017 | Memory and retention controls | Team | — | 7 | BACKLOG | Phase 2 | User-controlled memory operations |
| NAI-018 | Allow-listed task engine | Team | — | 8 | BACKLOG | Phase 7 | No unrestricted command execution |
| NAI-019 | Load/concurrency testing | Team | — | 10 | BACKLOG | Phase 5 | Results recorded |
| NAI-020 | Nigerian language evaluation | Team | — | 11 | BACKLOG | Phase 5 | Per-model capability report |
| NAI-021 | IoT/robotics integration layer | Team | — | 12 | BACKLOG | Phase 10 | Device auth and emergency stop |

## Notes

- "IN PROGRESS" tasks are not claimed as working until tests pass.
- Sesame tasks remain isolated from application code; see `third_party/csm/` and `nai-runtime/text_to_speech/sesame/`.
