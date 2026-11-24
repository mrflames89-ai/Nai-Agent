# NAI — Technical Decisions

| ID | Decision | Reasoning | Consequences | Date |
| --- | --- | --- | --- | --- |
| DEC-001 | Software-first, modular, locally hosted architecture | Privacy goal and requirement to upgrade components independently | Services communicate through explicit interfaces; no monolithic model runtime | 2026-11-24 |
| DEC-002 | Sesame CSM as primary TTS engine | User-specified voice engine; local inference requirement | Separate adapter layer; third-party repo kept isolated and unmodified | 2026-11-24 |
| DEC-003 | Do not mark Sesame integration complete until the official example runs | Requirement to avoid false claims; machine lacks CUDA | SESAME-02/03 blocked; no production-ready TTS claim | 2026-11-24 |
| DEC-004 | FastAPI + SQLAlchemy backend, Next.js/TypeScript frontend | Specified initial stack | Async endpoints; typed schemas; DB-backed auth from the start | 2026-11-24 |
| DEC-005 | SQLite + aiosqlite for development, PostgreSQL for deployment | Spec allows SQLite for development; no Docker installed locally | Database URL configurable; SQLAlchemy models kept portable | 2026-11-24 |
| DEC-006 | AI provider abstraction with an offline mock provider | Enables verified end-to-end text tests before Ollama is installed | `NAI_AI_PROVIDER=mock` must never be the default in production | 2026-11-24 |
| DEC-007 | No hardware/IoT code in initial phases | Phase 12 is explicitly future work | `integrations/` contains documentation only | 2026-11-24 |
| DEC-008 | Hashed session tokens stored in DB rather than JWT | Simpler revocation for a local multi-user server | Requires DB lookup per authenticated request | 2026-11-24 |
