# NAI — Model Registry

"Installed" means the runtime and weights are present **and** a smoke test has passed. Nothing below is claimed as installed yet.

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
| Deployment status | Blocked — no CUDA GPU, Python 3.15 vs recommended 3.10, model access not configured |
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

## Speech recognition (future)

| Field | Value |
| --- | --- |
| Name | Whisper.cpp `base.en`, then `small.en` |
| Status | NOT INSTALLED |
| Licence | Verify model and runtime terms |
| Notes | Evaluate noise handling and silence separately from Sesame |

## Wake word (future)

| Field | Value |
| --- | --- |
| Name | openWakeWord — "Hey NAI" |
| Status | NOT INSTALLED; custom training not attempted |
