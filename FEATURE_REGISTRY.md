# NAI — Feature Registry

A UI element alone never marks a feature complete. Backend, frontend, tests, and documentation must all be accounted for.

| Feature | Phase | Backend | Frontend | Tests | Docs | Status |
| --- | --- | --- | --- | --- | --- | --- |
| Health/status API | 0 | Implemented | Status page implemented | Passing | API doc present | COMPLETED |
| Registration | 9 | Implemented | Auth form implemented | Passing | Setup doc present | COMPLETED |
| Login/logout/session | 9 | Implemented | Auth/settings implemented | Passing | Security doc present | COMPLETED |
| Text conversation (streaming) | 1 | Implemented | Chat page implemented | Backend/WebSocket passing; live browser check pending | API doc present | TESTING |
| Conversation history | 2 | Implemented | Sidebar with load implemented | Isolation + retrieval passing | API doc present | COMPLETED |
| Settings | 2 | User endpoint implemented | Profile/privacy page implemented | Auth tests passing | Setup doc present | COMPLETED |
| Microphone capture | 3 | — | Disabled placeholder | — | — | BACKLOG |
| Whisper transcription | 3 | Not implemented | — | — | Compatibility note pending | BACKLOG |
| Sesame speech generation | 4 | Adapter refuses unverified generation | Playback disabled | Adapter status test passing | Compatibility doc present | BLOCKED |
| Complete voice loop | 5 | — | — | — | — | BACKLOG |
| Wake word | 6 | Not implemented | Privacy placeholder present | — | — | BACKLOG |
| Memory management | 7 | Table only | Disabled placeholder | — | — | BACKLOG |
| Controlled task execution | 8 | Table only | Not implemented | — | — | BACKLOG |
| Nigerian languages | 11 | — | — | — | Sesame language caveat documented | BACKLOG |
| MQTT/device control | 12 | Not implemented | Not implemented | — | — | BACKLOG |
