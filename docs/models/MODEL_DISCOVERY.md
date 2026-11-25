# Phase 11 — Model discovery

Discovery was performed **before any download or install**. No model weights,
repositories, or datasets were fetched during research; only public model-card
metadata and API responses were read. A discovery result is a *candidate*, not
a capability claim.

Target varieties: Nigerian English (`en`), Nigerian Pidgin (`pcm`), Yoruba
(`yo`), Hausa (`ha`), Igbo (`ig`).

## Strategy

1. Search public model indexes and primary model cards for each task and variety.
2. Record provider, identifier, pinned revision, licence, size, runtime needs,
   and stated dataset/evaluation method.
3. Exclude gated, non-commercial, or custom-licensed artefacts from automated
   management even when technically interesting.
4. Select the smallest credible, licence-compatible candidate that covers the
   most targets, and evaluate it locally before any integration.
5. Record every rejection reason so later phases do not repeat the search.

## ASR candidates

| Candidate | Identifier | Licence | Coverage | Decision |
| --- | --- | --- | --- | --- |
| NaijaVox-2.0 | `Axiveri/NaijaVox-2.0` | Apache-2.0 | en, pcm, yo, ha, ig | **Selected for first local evaluation.** Only candidate found with all five varieties and a permissive licence. |
| Whisper large-v3 | `openai/whisper-large-v3` | Apache-2.0 | en, yo, ha | Secondary baseline; no native Igbo/Pidgin tokens. |
| Whisper large-v3-turbo | `openai/whisper-large-v3-turbo` | MIT | en, yo, ha | Smaller/faster but decoder pruned; no Igbo/Pidgin. |
| Existing whisper.cpp `base.en` / `small.en` | local ggml | MIT (code) | en | Keep as the English production baseline; already measured locally. |

Primary sources: <https://huggingface.co/Axiveri/NaijaVox-2.0>,
<https://huggingface.co/openai/whisper-large-v3>,
<https://huggingface.co/openai/whisper-large-v3-turbo>, and
<https://github.com/ggml-org/whisper.cpp>.

NaijaVox-2.0 is a Whisper-large-v3 LoRA merge. Its card reports 50 samples per
language, greedy decoding, strict `jiwer` WER with no normalisation, and a
self-reported average of 22.58%. Those numbers are **publisher claims**; this
project does not adopt them as local results.

## LLM candidates

| Candidate | Identifier | Licence | Coverage | Decision |
| --- | --- | --- | --- | --- |
| Qwen3 4B | `qwen3:4b` via Ollama | Apache-2.0 | en | **Retain as baseline.** Real local Ollama inference already verified. Published language list excludes all five targets. |
| N-ATLaS 8B | `NCAIR1/N-ATLaS` | Custom research licence | en, ha, yo, ig | Blocked: gated, non-enterprise/1000-user cap, attribution/share-alike, limited code-switching, no official Ollama entry. |
| LLaMAX3-8B | `LLaMAX/LLaMAX3-8B` | MIT | en, ha, ig, yo | Not selected: no Pidgin, no verified official GGUF/Ollama build, no local evaluation. |

Primary sources: <https://ollama.com/library/qwen3>,
<https://huggingface.co/NCAIR1/N-ATLaS>,
<https://huggingface.co/LLaMAX/LLaMAX3-8B>.

## Language identification

No reliable local LID model was found that covers all five varieties.

- CLD3 covers `ha`, `ig`, `yo` but not `pcm`.
- fastText's published set covers `yo` but not the other targets.
- Whisper language tokens cover `yo` and `ha` but not `ig` or `pcm`.
- Pidgin requires purpose-built resources and remains the largest gap.

Consequence: NAI exposes no LID claim. `auto` returns the configured English
baseline with an explicit fallback reason; manual selections are honoured but
labelled unverified. See `backend/app/services/language.py`.

## TTS candidates

| Candidate | Licence | Coverage | Decision |
| --- | --- | --- | --- |
| Sesame CSM 1B | Apache-2.0 code; checkpoint terms require review | en | Isolated in `third_party/csm/`, non-generating. SESAME-02/03 blocked (no CUDA, Python 3.15 vs 3.10, no weights/token, no ffmpeg, no isolated env). |
| WazobiaVoice | Custom research / non-commercial | en, pcm, yo, ha, ig | Blocked: gated, non-commercial, Yoruba tonal issues reported by publisher. |
| MMS-TTS Yoruba / Pidgin | CC-BY-NC-4.0 | yo, pcm | Blocked: non-commercial, legacy VITS quality, no local audio. |
| Murivo TTS 21M Hausa | Apache-2.0 | ha | Interesting CPU-friendly candidate, but no local generation or quality evaluation. Not integrated. |
| finanfa Hausa TTS | Apache-2.0 | ha | Same status as above: discovery only. |

Primary sources: <https://github.com/SesameAILabs/csm>,
<https://huggingface.co/Axiveri/WazobiaVoice>,
<https://huggingface.co/facebook/mms-tts-yor>,
<https://huggingface.co/samuelolubukun/murivo-tts-21m-hausa>,
<https://huggingface.co/finanfa-tech/finanfa-hausa-tts-v1>.

**No TTS language is claimed.** A model card is not generated audio.

## Dataset and licence notes

- Mozilla Common Voice: CC0, but distributed via Mozilla Data Collective with
  re-hosting and identity-work restrictions. Not re-hosted here.
- FLEURS: CC-BY-4.0; commonly used for Yoruba/Hausa/Igbo evaluation.
- WaxalNLP: mixed CC-BY / CC-BY-SA.
- NaijaVoices: CC-BY-NC-SA; not usable for a commercial-default assistant.
- `asr-nigerian-pidgin/nigerian-pidgin-1.0`: CC BY 4.0.

Dataset licences are tracked separately from model-card licences. A permissive
model licence does not automatically make its training data permissive.

## Reproducing discovery

Discovery used public read-only requests, for example:

```powershell
.\.venv\Scripts\python.exe -c "import json,urllib.request; d=json.load(urllib.request.urlopen('https://huggingface.co/api/models/Axiveri/NaijaVox-2.0?blobs=true')); print(d['sha'])"
```

The exact pinned revision is recorded in
`backend/app/services/models/catalog.py` and `MODEL_REGISTRY.md`.
