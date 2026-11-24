# Cross-cutting tests

Backend module tests live in `backend/tests/`; runtime adapter tests live in `nai-runtime/text_to_speech/tests/`. This directory is reserved for end-to-end, security, and performance suites that span multiple services.

Run the current suites from the repository root:

```powershell
.\.venv\Scripts\python.exe -m pytest backend/tests nai-runtime/text_to_speech/tests -q
```
