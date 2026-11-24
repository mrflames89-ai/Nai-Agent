# Ollama Installation and Verification (Windows)

Ollama is the local inference runtime for NAI. It must stay bound to loopback; NAI's backend is the only client.

## Install

### Option A — winget (used on the development host)

```powershell
winget install --id Ollama.Ollama -e --accept-package-agreements --accept-source-agreements --scope user
```

Close and reopen PowerShell so `ollama.exe` is on `PATH`. Then:

```powershell
ollama --version
```

### Option B — manual installer

1. Download the Windows installer from https://ollama.com/download.
2. Run the installer for your user account.
3. Open a new PowerShell window and confirm `ollama --version`.

### Option C — portable release archive

For restricted hosts or slow installer downloads, the official GitHub release assets include `ollama-windows-amd64.zip` (CUDA-enabled) and `ollama-windows-amd64-rocm.zip` (smaller). Download the asset, verify its SHA-256 against `sha256sum.txt` from the same release, extract it, and run `ollama.exe serve` from the extracted folder. The CPU runner is used when no compatible GPU is detected. Record the exact version and asset used in `MODEL_REGISTRY.md`.

## Start the service

The desktop installer normally starts Ollama automatically and registers it at logon. If it is not running:

```powershell
ollama serve
```

Keep this process running. Do not publish its port to the LAN. NAI contacts it at `http://127.0.0.1:11434` by default.

## Pull and verify the model

```powershell
ollama pull qwen3:4b
ollama list
ollama show qwen3:4b
```

`ollama show` reports the family, parameter size, and quantization level. Record these in `MODEL_REGISTRY.md`.

## Point NAI at the real provider

Create `.env` from `.env.example` and set:

```text
NAI_AI_PROVIDER=ollama
NAI_OLLAMA_BASE_URL=http://127.0.0.1:11434
NAI_OLLAMA_MODEL=qwen3:4b
NAI_OLLAMA_TIMEOUT_SECONDS=600
```

Then start the backend:

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.app.main:app --reload --port 8000
```

Verify:

```powershell
Invoke-RestMethod http://127.0.0.1:8000/api/v1/health/ai | ConvertTo-Json
```

`provider` should be `ollama` and `available` should be `true`.

## Troubleshooting

| Symptom | Action |
| --- | --- |
| `ollama` not recognised | Reopen PowerShell; check `%LOCALAPPDATA%\Programs\Ollama` |
| Health says unreachable | Run `ollama serve` and check the process |
| Health says model not found | Run `ollama pull qwen3:4b` and confirm exact tag with `ollama list` |
| Generation times out | Increase `NAI_OLLAMA_TIMEOUT_SECONDS`; CPU-only 4B inference is slow |
| Model download fails | Check network/proxy and retry `ollama pull qwen3:4b` |
| Installer download is very slow | The Windows installer is ~1.86 GB. Verify the signed release checksum from GitHub's `sha256sum.txt`; a range-based parallel download can be used if a single stream is throttled |
| CORS error in browser | Add `http://localhost:3000` to `NAI_CORS_ORIGINS` |

## Benchmarking and live checks

```powershell
.\.venv\Scripts\python.exe scripts/benchmark_ollama.py
.\.venv\Scripts\python.exe scripts/live_integration_check.py
```

Results are written to `reports/`. Never paste estimated numbers into `TEST_REPORT.md`; use the generated measurements.
