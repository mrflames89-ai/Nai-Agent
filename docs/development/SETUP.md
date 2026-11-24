# NAI — Development Setup

## Prerequisites

- Windows 11 (validated environment) or another supported OS.
- Python 3.10+ for model runtimes; the NAI backend venv has been created with the available Python 3.15.
- Node.js 22 LTS or newer.
- Git.
- Ollama for real local text inference (optional for the mock-provider smoke test).
- PostgreSQL for deployment; SQLite is used for local development.

## 1. Repository

```powershell
cd C:\Users\CYBER LAB\Downloads\NAI
git init
Copy-Item .env.example .env
```

Generate a real `NAI_SECRET_KEY` before sharing the server with anyone.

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

The mock provider is deterministic and exists only for development/tests. Never enable it in production.

### Real local LLM

Follow [`OLLAMA.md`](OLLAMA.md) for Windows installation, model pull, verification, benchmarking, and troubleshooting. In short:

```powershell
$env:NAI_AI_PROVIDER = "ollama"
$env:NAI_OLLAMA_MODEL = "qwen3:4b"
$env:NAI_OLLAMA_TIMEOUT_SECONDS = "600"
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload --port 8000
```

Keep Ollama bound to localhost. Record measured latency and RAM in `TEST_REPORT.md`.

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

## 4. Sesame CSM (separate track — not part of the normal dev loop)

```powershell
.\scripts\setup_sesame.ps1
```

See `docs/sesame/SESAME_COMPATIBILITY.md`. The official example must run before any integration claim is made. This machine currently lacks CUDA; expect this track to remain blocked until hardware or an approved CPU plan is available.

## Common problems

| Problem | Fix |
| --- | --- |
| `npm.ps1 cannot be loaded` | Use `npm.cmd` / `npx.cmd` |
| `No module named ...` | Confirm you are using `.venv\Scripts\python.exe` |
| CORS error from browser | Add the frontend origin to `NAI_CORS_ORIGINS` |
| Chat returns provider error | Check Ollama is running and the model tag is pulled; health endpoint reports availability |
| Database locked | Only one dev backend process should use the SQLite file |
