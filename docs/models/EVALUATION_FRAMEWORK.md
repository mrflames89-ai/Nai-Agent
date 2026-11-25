# Phase 11 — Evaluation framework

The framework separates **file integrity** from **capability**. A downloaded
file with a matching SHA-256 is intact; it is not thereby accurate, fast
enough, safe, or suitable for NAI.

## Stages

| Stage | Evidence | Status granted |
| --- | --- | --- |
| Discovery | Primary-source model card and metadata | none (candidate only) |
| Integrity | Exact pinned revision, exact URL allow-list, size checks for all files and SHA-256 where the publisher supplied one | `FILE_HASHES_VERIFIED` if every file is hash-pinned, otherwise `FILE_INTEGRITY_VERIFIED` |
| Smoke | Real local inference on published fixtures | `COMPLETED_SMOKE` in the evaluation report |
| Capability | Smoke passed, latency/resource limits reviewed, limitations documented | `CAPABILITY_VERIFIED` via `manage_models.py mark-verified` |
| Production | Route enabled behind configuration and monitored | `VERIFIED` in the language matrix |

For NaijaVox-2.0 only `model.safetensors` has a publisher SHA-256; the small
config/tokenizer files are checked by exact size plus the SHA-256 observed at
install time, so its integrity state is `FILE_INTEGRITY_VERIFIED`. Only `mark-verified` can promote a model to
`CAPABILITY_VERIFIED`, and it requires an existing evaluation report on disk
whose status is `COMPLETED_SMOKE`, contains real sample entries, and lists no
blockers. There is no HTTP endpoint that
performs downloads or promotes a model.

## Fixed fixture set

`fixtures/naijavox_samples.json` contains ten publisher-provided samples (two
per language) with verbatim reference texts, sizes, and SHA-256 values. They
are used to detect gross failures and to produce a qualitative transcript
sample. **Ten samples cannot establish an acceptance metric.** Any WER number
derived from them is reported as a smoke measurement with the sample count
attached.

No private user recording is ever used for evaluation or sent externally.

## Measurement policy

- `strict_wer`: `jiwer.wer(reference, hypothesis)` with publisher text verbatim.
- `normalised_wer`: lowercase and punctuation removal only; diacritics and
  combining marks are preserved. No transliteration or Unicode folding.
- `strict_cer`: `jiwer.cer` where available.
- `real_time_factor`: inference seconds divided by audio duration.
- Resource snapshot: Python/platform, logical CPUs, RAM, PyTorch version, CUDA
  availability, and effective device/dtype.
- Dtype policy: `--dtype auto` selects float16 on CUDA, float32 on a CPU with at
  least 4 GB available RAM, and float16 on a CPU below that threshold (the
  measured host had ~2.4 GB free). Explicit `--dtype` values are honoured. The
  choice, the reason, and the RAM observed at start are recorded as
  `dtype_selection`; CPU float16 is documented as potentially slower.
- Decoder mode: publisher decoder prompt (`<|startoftranscript|>`, language
  token, `<|transcribe|>`, `<|notimestamps|>`) with a 448-position budget when
  all custom tokens exist; because pinned Transformers counts the four prompt
  tokens inside that budget, `max_new_tokens` is capped at 444 and the report
  records both requested and effective values. Otherwise standard generate is
  used, recorded explicitly in the report. If `AutoProcessor` drops the custom `<|pcm|>` / `<|ig|>` tokens, the
  tokenizer is rebuilt from the locally downloaded and hashed `tokenizer.json`
  (no network call), and the report records `tokenizer_source`. A minimal local
  processor shim supplies feature extraction plus token decode because pinned
  Transformers 4.48 rejects a fast tokenizer in its `WhisperProcessor`; no
  installed package is modified.

## Reproducing

```powershell
# 1. Isolated runtime, never the backend venv
python -m venv .venv-nlp
.\.venv-nlp\Scripts\python.exe -m pip install torch==2.15.0 transformers==4.48.3 protobuf==7.36.2 accelerate==1.16.0 soundfile==0.14.0 jiwer==4.0.0 numpy psutil

# 2. Operator-driven download through the allow-listed manager
.\.venv\Scripts\python.exe scripts/manage_models.py plan naijavox-2.0
.\.venv\Scripts\python.exe scripts/manage_models.py --yes install naijavox-2.0
.\.venv\Scripts\python.exe scripts/manage_models.py --yes install naijavox-2.0-samples

# 3. Real evaluation
.\.venv-nlp\Scripts\python.exe scripts/evaluate_nigerian_asr.py `
  --model-dir data/models/naijavox-2.0/<revision> `
  --samples-dir data/models/naijavox-2.0-samples/<revision>/audio_samples
```

`transformers` is pinned to 4.48.3: 5.24.1 imports `torch._dynamo`, whose
2.15.0 build (the only wheel available for Python 3.15 on this host) raises
`ImportError: NP_SUPPORTED_MODULES` during package initialisation. The v4 pin
loads Whisper locally without that path; the script selects `torch_dtype` on v4
and `dtype` on v5 so the reported dtype always matches the loaded model.

The evaluation script writes `reports/naijavox_evaluation.json`. If any step
fails, `status` is `BLOCKED`, `samples` is empty, and the reason is listed under
`blockers`. It exits non-zero; no score is synthesised.

## Acceptance gates (not yet passed)

- A representative, licensed evaluation set per variety — not ten samples.
- WER/CER and RTF targets agreed per variety and recorded in `DECISIONS.md`.
- Manual listening for tonal languages and Pidgin code-switching.
- Hallucination and repetition checks on silence/noise.
- licence review of training data and deployment terms.
- Resource profile on this host, including CPU-only latency.

Until those gates pass, the English whisper.cpp route remains the only
production ASR route and no TTS language is claimed.
