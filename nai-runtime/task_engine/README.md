# Task Engine (Phase 8)

The runtime allow-list in `tools.py` is the only source of executable tool names. It exposes:

| Tool | Confirmation | Behaviour |
| --- | --- | --- |
| `clock` | No | Returns the current UTC time. |
| `calculate` | No | Evaluates a bounded arithmetic expression with an AST walker, not `eval`. |
| `conversation.summary` | No | Returns a deterministic, extractive summary of recent owned messages. |
| `reminder.create` | Yes | Stages a reminder; applies it only after explicit confirmation. |
| `note.create` | Yes | Stages a user memory entry; applies it only after explicit confirmation. |

Hard rules:

- There is no shell, arbitrary Python, unrestricted database access, or automatic LLM command execution.
- Every tool name and argument is validated against a fixed contract. Unknown tools, unknown keys, overlong text, and out-of-range values fail closed.
- Mutating tools return a side-effect plan that the backend stores as a pending `TaskRecord`; the stored payload is revalidated against the allow-list on confirmation.
- Confirmation requires a separate authenticated request containing exactly `{"confirm": true}`; cancellation clears the stored payload.
- Task history and audits expose metadata only, never reminder/note content or raw arguments.

Run the runtime-neutral tests with:

```powershell
.\.venv\Scripts\python.exe -m pytest nai-runtime/task_engine/tests -q
```
