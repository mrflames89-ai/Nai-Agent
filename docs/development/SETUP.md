# NAI — Development Setup

## Prerequisites

- Windows 11 (validated environment) or another supported OS.
- Python 3.10+ for model runtimes; the NAI backend venv has been created with the available Python 3.15.
- Node.js 22 LTS or newer.
- Git.
- Ollama for real local text inference (optional for the mock-provider smoke test).
- whisper.cpp CPU release for Phase 3 speech recognition (installer below; ffmpeg is not required).
- PostgreSQL for deployment; SQLite is used for local development.

## 1. Repository

```powershell
cd C:\Users\CYBER LAB\Downloads\NAI
git init
Copy-Item .env.example .env
```

Generate a real `NAI_SECRET_KEY` before sharing the server with anyone.

## One-command local deployment

Once the backend venv, `frontend/node_modules`, and Ollama are installed:

```powershell
.\scripts\start_local.cmd
```

This starts the backend at `http://127.0.0.1:8000` with `NAI_AI_PROVIDER=ollama`
and `NAI_STT_PROVIDER=whisper_cpp`, and the Next.js client at
`http://127.0.0.1:3000`. It starts only services that are not already listening,
writes logs and PID files under `logs/`, and prints live health for backend, STT,
wake word, frontend, and Ollama. Use `-Status` to inspect and `-Stop` to stop
services started by the launcher. It never enables the mock providers.

The remaining sections describe the same setup manually and are useful when
troubleshooting a component.

## 2. Backend

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\.venv\Scripts\python.exe -m pytest backend/tests -q
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload --port 8000
```

Health check: `http://127.0.0.1:8000/api/v1/health`.

### Offline smoke test (no Ollama)

```powershell
$env:NAI_AI_PROVIDER = "mock"
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload --port 8000
```

The text mock provider is deterministic and exists only for development/tests. Never enable it in production; production also requires real whisper.cpp STT.

### Real local LLM

Follow [`OLLAMA.md`](OLLAMA.md) for Windows installation, model pull, verification, benchmarking, and troubleshooting. In short:

```powershell
$env:NAI_AI_PROVIDER = "ollama"
$env:NAI_OLLAMA_MODEL = "qwen3:4b"
$env:NAI_OLLAMA_TIMEOUT_SECONDS = "600"
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload --port 8000
```

Keep Ollama bound to localhost. Record measured latency and RAM in `TEST_REPORT.md`.

### Local speech recognition

```powershell
.\scripts\setup_whisper.ps1
$env:NAI_STT_PROVIDER = "whisper_cpp"
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload --port 8000
```

The installer downloads the verified b5907 Windows CPU runtime and `base.en` + `small.en` models, checks SHA-256 digests, and writes to git-ignored `third_party/whispercpp/`. `base.en` is the default; `small.en` is available but slower and slightly worse on the fixed fixture. No external STT API or ffmpeg is used.

Verify:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health/stt
```

Expected detail on the verified host: `whisper.cpp version: 1.9.6`, provider `whisper_cpp`, model `base.en`, `available = true`.

Optional reproducible evidence:

```powershell
.\.venv\Scripts\python.exe scripts/evaluate_stt.py --model base.en --model small.en
.\.venv\Scripts\python.exe scripts/live_stt_check.py
```

The latter needs the backend running with `NAI_AI_PROVIDER=ollama` and `NAI_STT_PROVIDER=whisper_cpp`. It writes `reports/live_stt.json`; the evaluation writes `reports/stt_evaluation.json`. Fixtures are locally synthesized English WAVs under a temporary directory, not raw committed audio.

## 3. Frontend

In PowerShell use `npm.cmd`, not `npm.ps1`, unless execution policy has been changed.

```powershell
cd frontend
npm.cmd install
npm.cmd run dev
```

Open `http://localhost:3000`. Next.js reads frontend configuration from `frontend/.env.local`, not the root `.env`:

```powershell
Copy-Item .env.example .env.local
```

Change `NEXT_PUBLIC_API_BASE_URL` there if the backend is not at `http://127.0.0.1:8000`.

Browser microphone capture requires the browser's own OS permission grant. `localhost` is a secure context, but the embedded verification browser denied `getUserMedia` with `NotAllowedError`; that flow was verified with a synthetic local speech stream through the real MediaRecorder/WAV pipeline. Physical mic permission remains unverified on this host. Use the Speak, Stop recording, and Cancel controls; transcripts appear in an editable textbox before sending.

## 4. Sesame CSM (separate track — not part of the normal dev loop)

```powershell
.\scripts\setup_sesame.ps1
```

`setup_sesame.ps1` now provisions a complete isolated Python 3.10/CUDA runtime (`.venv-sesame/`) and verifies the pinned checkout. For a teammate's CUDA laptop, follow [`docs/sesame/SESAME_DEPLOYMENT.md`](../sesame/SESAME_DEPLOYMENT.md): setup, `scripts/evaluate_sesame.py` for real audio evidence, `scripts/start_sesame.cmd` for the loopback service, then `NAI_TTS_PROVIDER=sesame`. Generation stays fail-closed until the evidence gate passes. See `docs/sesame/SESAME_COMPATIBILITY.md` for upstream facts. This development machine still lacks CUDA and Python 3.10, so SESAME-02/03 remain BLOCKED here; no audio is generated or claimed on this host.

## Common problems

| Problem | Fix |
| --- | --- |
| `npm.ps1 cannot be loaded` | Use `npm.cmd` / `npx.cmd` |
| `No module named ...` | Confirm you are using `.venv\Scripts\python.exe` |
| CORS error from browser | Add the frontend origin to `NAI_CORS_ORIGINS` |
| Chat returns provider error | Check Ollama is running and the model tag is pulled; health endpoint reports availability |
| `STT: unavailable` on status page | Run `scripts/setup_whisper.ps1`, check `NAI_WHISPER_CLI_PATH` / `NAI_WHISPER_MODEL_PATH`, then call `/api/v1/health/stt`. If the detail is a large non-zero exit code (for example `3236495362`), check `Microsoft-Windows-CodeIntegrity/Operational` — Smart App Control can block the unsigned `ggml-base.dll`. This is a host policy, not a model error; text chat remains usable and no STT capability is claimed. |
| `.ps1` will not run on this system | Use the `scripts\start_local.cmd` wrapper or `powershell.exe -NoProfile -ExecutionPolicy Bypass -File ...`; no system-wide execution policy change is needed. |
| Status page returns HTTP 500 after `npm run build` | A production build rewrites `.next` chunks used by `next dev`. Restart the frontend (for example `scripts\start_local.cmd -Stop` then `scripts\start_local.cmd`) before browsing again. |
| `NotAllowedError` on Speak | Grant microphone permission in the browser; embedded verification browser could not be granted permission |
| Upload rejected as 415/422 | Use 16-bit PCM WAV, not compressed audio; keep it under 30 s / 12 MB |
| Production refuses to start | Set `NAI_AI_PROVIDER=ollama`, `NAI_STT_PROVIDER=whisper_cpp`, and a real `NAI_SECRET_KEY` |
| Database locked | Only one dev backend process should use the SQLite file |
