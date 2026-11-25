# NAI Runtime Interfaces

This directory contains NAI-owned interfaces and adapters for local model runtimes. It is separate from `backend/` (API/gateway) and `third_party/` (unmodified upstream code).

| Directory | Purpose | Status |
| --- | --- | --- |
| `speech_to_text/` | Whisper.cpp adapter | Planned (Phase 3) |
| `language_model/` | Runtime-neutral model notes; active adapter lives in `backend/app/services/ai/` | Planned |
| `text_to_speech/` | TTS interface and Sesame adapter | Interface present; engine unverified |
| `wakeword/` | openWakeWord adapter | Planned (Phase 6) |
| `task_engine/` | Allow-listed tools with staged confirmation | Implemented (Phase 8) |
| `audio_manager/` | Playback/interruption lifecycle | Planned (Phases 4–5) |
| `inference_queue/` | Concurrency control | Planned (Phase 10) |

Import convention: add the `nai-runtime` directory to `PYTHONPATH` when running its tests. Directory names containing hyphens cannot be imported as Python packages.
