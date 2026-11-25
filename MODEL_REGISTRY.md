# NAI — Model Registry

"Installed" means the runtime and weights are present **and** a smoke test has passed. Each row states its own status; no unverified model is marked installed.

## Speech generation

| Field | Value |
| --- | --- |
| Name | Sesame CSM 1B |
| Source repository | https://github.com/SesameAILabs/csm |
| Code revision | `daed31e6d42cf71873999075de204fa37d2acec3` (2025-05-27) |
| Checkpoint | `sesame/csm-1b` on Hugging Face (also referenced as `sesame/csm_1b` in release notes) |
| Supporting model | `meta-llama/Llama-3.2-1B` (gated), Mimi audio codec (`kyutai/mimi`) |
| Code licence | Apache-2.0 (`third_party/csm/LICENSE`) |
| Model licence | Check the Hugging Face model card before deployment |
| Download status | NOT DOWNLOADED |
| Installation status | NOT INSTALLED; official example not run |
| Hardware requirement | CUDA-compatible GPU per official README; tested on CUDA 12.4/12.6 |
| Benchmark results | None |
| Deployment status | Blocked — readiness diagnostic recorded 6 blockers (no CUDA, Python 3.15 vs 3.10, no HF token/weights, no isolated env, no ffmpeg); see `reports/sesame_readiness.json` |
| Notes | Base model is not fine-tuned to a specific voice; non-English capacity is unreliable per official FAQ |

## Language model

| Field | Value |
| --- | --- |
| Name | Qwen3 4B (initial benchmark) |
| Runtime | Ollama |
| Model tag | `qwen3:4b` (verified with `ollama list`) |
| Model ID | `359d7dd4bcda` |
| Source | Ollama model library / Qwen project |
| Licence | Apache License 2.0 (reported by `ollama show qwen3:4b`) |
| Download status | DOWNLOADED; 2.5 GB model blob verified by Ollama during pull |
| Installation status | INSTALLED with Ollama v0.40.18; acceptance passed |
| Exact model details | architecture `qwen3`, 4.0B parameters, context length 262144, embedding length 2560, quantization `Q4_K_M` |
| Capabilities | completion, tools, thinking (`default true`, `levels true`) |
| Hardware requirement | Running on CPU only; no NVIDIA/CUDA device on this host |
| Ollama endpoint | `http://127.0.0.1:11434` (loopback only, server-side) |
| Benchmark results | Measured CPU run: 8.57–8.68 tokens/s, TTFT 20.6–46.7s; see `TEST_REPORT.md` and `reports/ollama_benchmark.json` |
| Deployment status | Sprint 2 accepted with the real provider; mock is tests-only |
| Alternatives | Evaluate smaller/larger Qwen variants after measuring latency and quality |

## Speech recognition

| Field | Value |
| --- | --- |
| Runtime | whisper.cpp Windows CPU release `b5907` (`whisper-bin-x64.zip`) |
| Runtime SHA-256 | `ecca07b277d943e9b9f4712856a144b857271a6b333104e511e1988e80db582b` |
| CLI | `third_party/whispercpp/bin/whisper-cli.exe`; reports `whisper.cpp version: 1.9.6` |
| Installer | `scripts/setup_whisper.ps1` verifies every download before use |
| Path policy | Runtime and weights are git-ignored under `third_party/whispercpp/`; no binaries or weights are committed |
| Model source | `https://huggingface.co/ggerganov/whisper.cpp` |
| `base.en` file | `ggml-base.en.bin`, 147,964,211 bytes, LFS `oid` SHA-256 `a03779c86df3323075f5e796cb2ce5029f00ec8869eee3fdfb897afe36c6d002` |
| `small.en` file | `ggml-small.en.bin`, 487,614,201 bytes, LFS `oid` SHA-256 `c6138d6d58ecc8322097e0f987c32f1be8bb0a18532a3f88f734d1bbf9c41e5d` |
| Hash note | Hugging Face `ETag`/`xetHash` values are not file SHA-256; use the LFS `oid` above |
| Default model | `base.en` (`small.en` installed but slower and slightly worse on the fixed fixture) |
| Installation status | INSTALLED and smoke-tested on this host; health reports `whisper_cpp/base.en` with version 1.9.6 |
| Measured quality | `base.en`: WER 8.1%, mean RTF 0.592; `small.en`: WER 8.94%, mean RTF 2.352 (8 locally synthesized en-US cases) |
| Deployment status | Phase 3 accepted with the real local engine; `mock`/`none` rejected in production |
| Privacy | Loopback/server-side only; no external STT API, no raw audio persisted |
| Limitations | English-only models; different human accents not verified; SI units/numbers are sometimes normalized (e.g. "nine" → "9", "four seven two nine" → "4729") |
| Licence | Runtime/model terms must be reviewed before deployment; not audited in this checkout |

## Wake word (future)

| Field | Value |
| --- | --- |
| Name | openWakeWord — "Hey NAI" |
| Status | NOT INSTALLED; custom training not attempted |
