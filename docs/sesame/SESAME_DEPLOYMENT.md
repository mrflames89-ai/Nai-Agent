# Sesame CSM — teammate deployment (Windows + NVIDIA GPU)

_This document is deployment infrastructure, not a claim that Sesame works. SESAME-02/03 are still BLOCKED on the current development host (no CUDA GPU, Python 3.15, no HF token/weights). The commands below are intended for a teammate's CUDA laptop. Generation stays fail-closed until real local audio evidence is produced there._

## What was added

| Path | Purpose |
| --- | --- |
| `scripts/setup_sesame.ps1` | SESAME-02: isolated Python 3.10 venv (`.venv-sesame/`), CUDA torch wheels, pinned upstream deps, pinned checkout check, CUDA verification. No weights downloaded. |
| `scripts/evaluate_sesame.py` | SESAME-03: generates one real utterance locally, validates the WAV, writes `reports/sesame_evaluation.json`. Raw audio goes only to git-ignored `reports/sesame_audio/`. |
| `nai-runtime/text_to_speech/sesame/service.py` | Loopback-only (`127.0.0.1:9010`) service. Every `/synthesize` request is refused unless the local evidence gate passes. |
| `nai-runtime/text_to_speech/sesame/gate.py` | Fail-closed evidence check: pinned commit + `generation_verified=true` + audio hash. |
| `backend/app/services/tts/sesame_http.py` | Backend adapter; refuses non-loopback URLs and depends on the service's gate. No torch in the backend. |
| `POST /api/v1/tts/synthesize` | Authenticated endpoint returning `audio/wav`; metadata-only audit (no text or audio in the DB). |
| `scripts/start_sesame.ps1` / `.cmd` | Start/status/stop the loopback service with logs and PID files under `logs/`. |

## Prerequisites on the teammate's laptop

1. Windows 11 with an NVIDIA CUDA GPU (the pinned runtime requires CUDA; CPU is deliberately not accepted).
2. Signed Python **3.10** installed (not 3.11/3.12/3.15). Install from python.org and note the `python.exe` path.
3. Git, NVIDIA driver with CUDA support, and access to `https://huggingface.co/sesame/csm-1b` with a Hugging Face token that has accepted the model terms.
4. ffmpeg on PATH (optional for WAV-only use, but the upstream docs list it; install if torchaudio complains).
5. No model weights or HF token should ever be committed. Keep them in the local HF cache only.

## Step 1 — clone/pull and prepare the isolated runtime

```powershell
cd C:\Users\<you>\Downloads\NAI
git pull origin main
.\scripts\setup_sesame.ps1 -PythonExe "C:\Users\<you>\AppData\Local\Programs\Python\Python310\python.exe"
```

The script creates `.venv-sesame/`, verifies the pinned `third_party/csm` checkout (`daed31e6d42cf71873999075de204fa37d2acec3`), installs `torch==2.4.0`/`torchaudio==2.4.0` from the CUDA index, installs the remaining pinned dependencies, substitutes `triton-windows` where needed, and prints the CUDA device name. If Python 3.10 or CUDA is missing, it stops with an explicit error. It does **not** download model weights or generate audio.

Override the CUDA wheel index if your driver needs a different build, e.g. `-TorchIndexUrl https://download.pytorch.org/whl/cu126`.

## Step 2 — configure Hugging Face access and produce real evidence

```powershell
$env:HF_TOKEN = "<your-token>"   # never commit or paste this into reports
.\.venv-sesame\Scripts\python.exe scripts/evaluate_sesame.py
```

The script uses the pinned upstream `generator.py` path, downloads/caches the gated weights through `huggingface_hub` on this machine only, generates one short utterance, validates the WAV (duration, non-silence, hash), and writes `reports/sesame_evaluation.json`. It stores only a SHA-256 of the prompt text — never the token, the text, or raw audio in the report. A human listening check is still required before any quality claim.

If execution fails, the report records the real blocker and `generation_verified=false`; the service will keep refusing generation. Do not hand-edit the report to force generation.

## Step 3 — start the loopback Sesame service

```powershell
.\scripts\start_sesame.cmd
.\scripts\start_sesame.cmd -Status
.\scripts\start_sesame.cmd -Stop
```

The service binds only `127.0.0.1:9010`. `/health` reports `available=true` only when both the evidence gate and CUDA are present. `/synthesize` accepts `{"text": "...", "max_audio_length_ms": 10000}` and returns real `audio/wav` bytes. Set `NAI_SESAME_SERVICE_TOKEN` in both the service and backend environments if you want an extra bearer-token check on the loopback port; tokens are never logged.

## Step 4 — enable TTS in the NAI backend

```powershell
$env:NAI_TTS_PROVIDER = "sesame"
$env:NAI_SESAME_SERVICE_URL = "http://127.0.0.1:9010"
.\scripts\start_local.cmd
```

`NAI_TTS_PROVIDER=none` (the default) keeps the disabled provider. `sesame` constructs the HTTP adapter, which still fails closed if the service or gate is unavailable. Check `GET /api/v1/health/tts` and `GET /api/v1/health`.

Test the endpoint with an authenticated user:

```powershell
curl.exe -X POST http://127.0.0.1:8000/api/v1/tts/synthesize ^
  -H "Authorization: Bearer <token>" -H "Content-Type: application/json" ^
  -d "{\"text\":\"Hello from local voice generation.\"}" --output speech.wav
```

No frontend playback control is wired yet (SESAME-06). The endpoint is the infrastructure seam for it.

## Privacy and honesty boundaries

- All inference is local. No external AI inference API is used; Hugging Face is used only to fetch weights during explicit setup/evaluation.
- Model weights, raw audio, HF tokens, and session tokens are git-ignored and must never be committed.
- `generation_verified=true` in the report proves only that a non-silent WAV was generated locally from the pinned checkout. It does not prove voice quality, language coverage, or safety.
- The main development host remains BLOCKED: do not change `reports/sesame_readiness.json` or claim TTS there. Keep `third_party/csm/` unmodified.
- Voice adaptation requires rights and explicit consent; the base model is not a specific identity.

## Verification status on the current development host

Not run. No CUDA GPU, Python 3.10, HF token, weights, or `.venv-sesame` here. Only gate/adapter/endpoint tests with mocked transports were executed; the full backend/runtime suite is `153 passed` (2026-11-27). SESAME-02/03 stay BLOCKED until the teammate's real run is recorded.
