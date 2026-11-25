# Development Environment Report

_Inspected 2026-11-24 on the NAI development host; updated 2026-11-25 with verified local runtimes._

## Hardware

| Component | Finding |
| --- | --- |
| Machine | HP ProOne 240 23.8 inch G10 All-in-One Desktop PC |
| OS | Microsoft Windows 11 Pro, version 10.0.26300, build 26300 |
| CPU | Intel Core Ultra 5 125U, 12 cores / 14 logical processors, 1.30 GHz base |
| Cache | L2 10 MB, L3 12 MB |
| RAM | 15.48 GB total; ~1.5 GB free at inspection time |
| GPU | Intel Graphics, driver 32.0.101.7026, ~2 GB adapter memory (shared); **no NVIDIA/CUDA GPU** |
| Disk | C: ~290 GB free |
| Audio endpoints (checked 2026-11-25) | `Microphone Array (Realtek(R) Audio)` and `Speakers (Realtek(R) Audio)` report OK; additional USB/headset endpoints are present but not all report OK |
| Installed synthesis voices (checked 2026-11-25) | `Microsoft David Desktop` and `Microsoft Zira Desktop`, both `en-US`; no other System.Speech voices |

## Implications

- A CUDA-only model such as Sesame CSM cannot meet its documented requirement on this host. CPU execution is possible in principle but must be measured before any acceptance claim.
- Multiple concurrent local model sessions are unlikely to be viable. Begin with one reliable session.
- Available RAM may be a limiting factor for LLM + TTS running simultaneously.
- For reliable Sesame evaluation, an NVIDIA GPU machine or an approved CPU-based benchmark plan is needed.
- CPU whisper.cpp `base.en` transcription measured mean RTF 0.592 on eight local en-US fixtures; the one-slot queue prevents concurrent CPU contention.
- A physical microphone endpoint exists and is OK at the OS level; the embedded verification browser still denied `getUserMedia` permission, so browser-level capture remains unverified.
- Only two en-US synthesis voices are installed, so non-English or accent coverage cannot be evaluated from local fixtures.

## Installed tools

| Tool | Version / status |
| --- | --- |
| Git | 2.56.0.windows.2 |
| git-lfs | Installed |
| GitHub CLI (`gh`) | Installed |
| Python (system) | 3.15.1 at `C:\Program Files\Python315\python.exe` |
| py launcher | 3.15 only |
| pip | 26.2.2 |
| Node.js | 22.23.4 |
| npm / npx | 10.9.9 (use `npm.cmd` / `npx.cmd` in PowerShell) |
| Docker | Not installed |
| Ollama | v0.40.18 installed; `qwen3:4b` pulled; loopback API healthy |
| whisper.cpp | b5907 Windows CPU x64; `whisper-cli.exe` reports version 1.9.6; `base.en`/`small.en` verified and git-ignored |
| ffmpeg | Not installed (not needed for the WAV STT pipeline) |
| cmake | Not installed |

## PowerShell notes

- `npm.ps1` is blocked by the current execution policy. Use `npm.cmd` and `npx.cmd`, or set a scoped execution policy if the team approves it.
- The machine lacks ffmpeg; the Phase 3 WAV pipeline does not need it, but Sesame may need it for some audio operations.

## Baseline Python packages (system, before venv)

Only a small Jupyter/IPython-focused set was present (`ipykernel`, `ipython`, `psutil`, `tornado`, etc.). No PyTorch, FastAPI, or SQLAlchemy was preinstalled.
