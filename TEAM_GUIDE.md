# NAI — Team Guide

## Responsibilities

| Area | Owner | Notes |
| --- | --- | --- |
| Backend gateway / auth / API | Backend team | `backend/` |
| AI runtime adapters | Runtime team | `nai-runtime/` |
| Web client | Frontend team | `frontend/` |
| Sesame integration | Voice team | `nai-runtime/text_to_speech/sesame/` + `third_party/csm/` |
| Security review | Security reviewer | Required for auth, tool execution, and multi-user changes |
| Docs / tracking | All developers | Update trackers in the same PR as the change |

## Branch conventions

- `main` — verified working builds only.
- `feature/<task-id>-<short-name>` — e.g. `feature/NAI-004-health-endpoint`.
- `fix/<task-id>-<short-name>`.
- `docs/<topic>`.

## Pull request rules

1. Link the task ID from `TASK_BOARD.md`.
2. Describe what was tested with exact commands and results.
3. Update `PROJECT_STATUS.md`, `FEATURE_REGISTRY.md`, and `CHANGELOG.md` when behaviour or status changes.
4. Never commit secrets, generated databases, model weights, or raw microphone recordings.
5. Do not flip a task to COMPLETED until its acceptance criteria are verified.
6. Any third-party source change requires a documented reason and a licence check.

## Review checklist

- Types on both TypeScript and Python boundaries.
- User ownership enforced on every data query.
- Errors handled without leaking internals.
- Configuration supplied through environment variables.
- New dependencies checked for licence and Python/Node compatibility.
- Tests added for important logic.
