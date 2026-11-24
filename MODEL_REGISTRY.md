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
| Model tag | `qwen3:4b` (verify tag with `ollama list` after pull) |
| Source | Ollama model library / Qwen project |
| Licence | Verify the specific model card before deployment |
| Download status | NOT DOWNLOADED |
| Installation status | Ollama not installed |
| Hardware requirement | Unknown for this host; measure with 15.5 GB RAM and no CUDA GPU |
| Benchmark results | None |
| Deployment status | Planned for Sprint 1 acceptance |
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
