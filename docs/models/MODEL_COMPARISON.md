# Phase 11 — Model comparison

Scores below are **publisher-reported** unless a report path in `reports/`
says otherwise. Do not treat a model-card number as local verification.

## ASR

| Model | Licence | en | pcm | yo | ha | ig | Size | CPU | Local status |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| whisper.cpp `base.en` | MIT code | ✅ verified locally | ❌ | ❌ | ❌ | ❌ | ~142 MB | yes | `VERIFIED` for English; WER 8.1%, RTF 0.592 in `reports/stt_evaluation.json` |
| whisper.cpp `small.en` | MIT code | ✅ verified locally | ❌ | ❌ | ❌ | ❌ | ~466 MB | yes | `TESTED` for English; WER 8.94%, RTF 2.352 |
| NaijaVox-2.0 | Apache-2.0 | ✅ claimed | ✅ claimed | ✅ claimed | ✅ claimed | ✅ claimed | 3.09 GB | yes (slow) | first candidate selected; see `NAIJA_VOX_EVALUATION.md` |
| Whisper large-v3 | Apache-2.0 | ✅ | ❌ native token | ✅ | ✅ | ❌ native token | 3.09 GB | yes (slow) | discovery only |
| Whisper large-v3-turbo | MIT | ✅ | ❌ | ✅ | ✅ | ❌ | 1.62 GB | yes | discovery only |

Self-reported NaijaVox-2.0 WER (50 samples/language, strict `jiwer`, no
normalisation): Pidgin 14.7%, Nigerian English 19.6%, Yoruba 22.3%, Hausa
25.8%, Igbo 30.5%; mean 22.58%. These are **not NAI results**.

Decision: keep `base.en` as the production English route until NaijaVox-2.0
completes a real local evaluation and shows acceptable latency.

## LLM

| Model | Licence | pcm | yo | ha | ig | RAM | Decision |
| --- | --- | --- | --- | --- | --- | --- | --- |
| Qwen3 4B (`qwen3:4b`) | Apache-2.0 | ❌ | ❌ | ❌ | ❌ | ~3 GB | Keep baseline; real English Ollama inference verified locally. |
| N-ATLaS 8B | Custom research | ❌ | ✅ | ✅ | ✅ | ~16 GB | Rejected: gated, licence restrictions, limited code-switching, no official Ollama entry. |
| LLaMAX3-8B | MIT | ❌ | ✅ | ✅ | ✅ | ~8 GB | Not selected: no Pidgin, no verified GGUF/Ollama artifact, unevaluated. |

`NAI_LLM_MODELS_BY_LANGUAGE` can map a language code to another **already
installed** Ollama tag. It never downloads or launches a new model by itself.

## LID

| Approach | pcm | yo | ha | ig | Decision |
| --- | --- | --- | --- | --- | --- |
| CLD3 | ❌ | ✅ | ✅ | ✅ | Insufficient coverage; not integrated. |
| fastText | ❌ | ✅ | ❌ | ❌ | Insufficient coverage; not integrated. |
| Whisper tokens | ❌ | ✅ | ✅ | ❌ | Insufficient coverage; not integrated. |
| NAI heuristic markers | partial | partial | partial | partial | Metadata only; `language_identified` is always null. |

## TTS

| Model | Licence | pcm | yo | ha | ig | Local audio evaluated |
| --- | --- | --- | --- | --- | --- | --- |
| Sesame CSM 1B | Apache-2.0 code | ❌ | ❌ | ❌ | ❌ | No — blocked, isolated, non-generating |
| WazobiaVoice | Custom non-commercial | claimed | claimed | claimed | claimed | No — gated/blocked |
| MMS-TTS | CC-BY-NC-4.0 | claimed | claimed | ❌ | ❌ | No — blocked |
| Murivo 21M Hausa | Apache-2.0 | ❌ | ❌ | claimed | ❌ | No |
| Windows SAPI en-US voices | OS-provided | ❌ | ❌ | ❌ | ❌ | English fixture synthesis only; no accent coverage claim |

No row is marked as supported speech output. Status changes require generated
audio and a written listening/quality report.

## Per-language route status

| Variety | ASR | LLM | TTS | LID |
| --- | --- | --- | --- | --- |
| Nigerian English (`en`) | `VERIFIED` (whisper.cpp `base.en`) | `VERIFIED` (Qwen3, English) | `BLOCKED` | `BLOCKED` |
| Nigerian Pidgin (`pcm`) | `EXPERIMENTAL` (candidate identified) | `EXPERIMENTAL` | `BLOCKED` | `BLOCKED` |
| Yoruba (`yo`) | `EXPERIMENTAL` | `EXPERIMENTAL` | `BLOCKED` | `BLOCKED` |
| Hausa (`ha`) | `EXPERIMENTAL` | `EXPERIMENTAL` | `BLOCKED` | `BLOCKED` |
| Igbo (`ig`) | `EXPERIMENTAL` | `EXPERIMENTAL` | `BLOCKED` | `BLOCKED` |

Definitions: `IMPLEMENTED` means code exists; `TESTED` means an automated test
passed; `VERIFIED` means a real capability run passed; `EXPERIMENTAL` means a
candidate exists but is not accepted for production; `BLOCKED` means no usable
route. A UI label alone never changes a status.
