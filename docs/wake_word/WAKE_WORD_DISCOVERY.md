# Phase 6 — Wake word discovery and blockers

_Status: **BLOCKED**. Discovery, fail-closed interfaces, an isolated runtime,
and evaluation tooling are implemented; no wake-word activation or false-alarm
result is claimed._

## Primary sources checked

| Source | What it establishes |
| --- | --- |
| [openWakeWord README](https://raw.githubusercontent.com/dscripka/openWakeWord/main/README.md) | Open-source wake-word framework; pretrained models for common English phrases; custom-model training path exists; web streaming examples exist. |
| `openwakeword-0.6.0-py3-none-any.whl` metadata from PyPI | Requires Python ≥3.7; code licence Apache-2.0; runtime dependencies `onnxruntime<2,>=1.10.0`, `tqdm`, `scipy`, `scikit-learn`, `requests`; `full` extra adds torch/torchaudio/speechbrain/audiomentations. |
| README pretrained-model list | Included models are `alexa`, `hey mycroft`, `hey jarvis`, `hey rhasspy`, `current weather`, and `timers`. **There is no `hey nai` model.** |
| README licence notes | Pretrained models are licensed **CC BY-NC-SA 4.0**; code is Apache-2.0. The model licence is non-commercial and share-alike, so it is not a neutral production default. |

No model weights or audio datasets were installed during this discovery. No
microphone was opened and no audio was evaluated.

## Local checks executed on 2026-11-25

| Command | Observed result |
| --- | --- |
| `.\.venv\Scripts\python.exe -m pip index versions openwakeword` | `openwakeword (0.6.0)`; versions 0.6.0 down to 0.1.1 available. |
| `.\.venv\Scripts\python.exe -m pip download --no-deps ... openwakeword==0.6.0` | Wheel downloaded successfully; metadata inspected. |
| `.\.venv\Scripts\python.exe -m pip index versions onnxruntime` | `ERROR: No matching distribution found for onnxruntime`. |
| `.\.venv\Scripts\python.exe -c "importlib.util.find_spec(...)"` | `openwakeword=False`, `onnxruntime=False`. |
| `py -0p` | Only `C:\Program Files\Python315\python.exe` (Python 3.15) is installed. |
| `.\.venv\Scripts\python.exe scripts/check_wake_word_readiness.py` | Initially `acceptance_ready=False`, 6 blockers; evidence in `reports/wake_word_readiness.json`. |

## Browser status verification (2026-11-26)

The live Status page at `http://127.0.0.1:3000/status` was checked after the
backend restart. It showed `Wake word: DISABLED — Wake word detection is disabled;
no activation has been tested.` with availability `Unavailable`. The four health
requests (`/health`, `/health/ai`, `/health/stt`, `/health/wake-word`) returned
HTTP 200 and there were no application console errors. Evidence:
`reports/browser_phase6.json`. This verifies honest disclosure only; it is not
activation evidence.

## Isolated runtime checks (2026-11-26)

The Python 3.15 backend still has no `onnxruntime` wheel, so detection remains
fail-closed there by design. To evaluate wake-word models without contaminating
the backend, an isolated Python 3.11.9 environment was created by
`scripts/setup_wakeword.ps1` and verified at pinned versions: `pip==26.3`,
`numpy==1.26.4`, `onnxruntime==1.32.0`, `openwakeword==0.6.0`. The signed
python.org installer was hash-verified
(`5EE42C4EEE1E6B4464BB23722F90B45303F79442DF63083F05322F1785F5FDDE`) and
installed user-local without changing PATH. An uv-managed Python 3.11 was
rejected because Windows Application Control blocked its native modules.

`scripts/check_wake_word_readiness.py --python .venv-wakeword\Scripts\python.exe`
imports packages in that interpreter and now reports `acceptance_ready=False`
with **4** capability blockers: provider `none`, no local `hey nai` model, no
activation test, and no false-alarm measurement. The earlier 10-blocker report
was caused by a 30 s probe timeout during a venv rebuild, not by missing
packages; the timeout is now 120 s. No model was downloaded and no audio was
evaluated.

The evaluator `scripts/evaluate_wake_word.py` failed closed on its no-input path
(`measurement_complete=false blockers=1`) in `reports/wake_word_evaluation.json`.
Training a custom `hey nai` model would require the `full` extra (PyTorch,
torchaudio, SpeechBrain, audiomentations and related packages), which is
deliberately not installed into the backend environment.

## Why no pretrained model was adopted

1. **Wrong phrase.** None of the six pretrained phrases is `hey nai`; a
   pretrained `alexa`/`hey mycroft` model cannot be relabelled as `hey nai`.
2. **Licence mismatch.** Pretrained models are CC BY-NC-SA 4.0. That is not an
   appropriate silent default for a general assistant, even if the phrase
   matched.
3. **No local evidence.** Publisher claims are not local activation or
   false-alarm measurements. No English-only model result can establish
   performance for this project's phrase, speakers, or room.
4. **No backend runtime, and no model anywhere.** The required ONNX runtime is
   unavailable for the Python 3.15 backend; an isolated Python 3.11 runtime now
   exists, but there is still no `hey nai` model to load into it.

## Capability stages

| Stage | State | Evidence |
| --- | --- | --- |
| Discovery | COMPLETED | Primary-source README and wheel metadata above. |
| Isolated runtime | COMPLETED | Python 3.11.9 with pinned `onnxruntime==1.32.0` in `.venv-wakeword/`; packages import and versions recorded in `reports/wake_word_readiness.json`. |
| File integrity | NOT STARTED | No wake-word model file is pinned or downloaded. |
| Local smoke | NOT STARTED | No real detector and no positive/negative audio set. |
| Capability | BLOCKED | No activation rate, latency, or false-alarm rate measured. |
| Production | BLOCKED | `NAI_WAKE_WORD_PROVIDER=none` is the safe default; mock is rejected in production. |

## What was implemented

- Runtime-neutral contract in `backend/app/services/wake_word/`, including a
  disabled provider, a fail-closed `openwakeword` candidate, and a tests-only
  mock that **never** returns a positive detection.
- Configuration and public status exposure for provider, phrase, model path,
  threshold, upload limits, and rate limit. The default is `none`.
- Public `GET /api/v1/health/wake-word` and a wake-word entry in
  `GET /api/v1/health`.
- Authenticated `POST /api/v1/wake-word/evaluate`: validates 16-bit PCM WAV in
  memory, applies a rate limit, records metadata-only audits, and returns
  `activation_tested=false` / `false_alarm_rate_measured=false`.
- Readiness diagnostic `scripts/check_wake_word_readiness.py`, its runtime-aware
  `--python` option, and evidence in `reports/wake_word_readiness.json`.
- Isolated runtime setup script `scripts/setup_wakeword.ps1` and an evidence-first
  evaluator `scripts/evaluate_wake_word.py`; neither downloads a model or claims
  activation. See `docs/wake_word/WAKE_WORD_EVALUATION.md`.
- Browser disclosure evidence in `reports/browser_phase6.json`.

These are status, runtime, and validation surfaces. They are **not** a working
wake word.

## Acceptance gates still required

- A compatible isolated runtime with a pinned `onnxruntime` wheel and a
  documented Python version. COMPLETED: Python 3.11.9 with pinned `onnxruntime==1.32.0` in `.venv-wakeword/`.
- A custom `hey nai` model with exact source, revision, licence, and SHA-256
  recorded before it is used.
- A representative local positive set (multiple speakers/rooms) and negative
  set (speech, noise, music, silence).
- Locally measured activation rate, false activations per hour, and latency,
  with sample counts and confidence intervals where applicable.
- Confirmation that raw audio is never persisted or sent externally, including
  in audit records and browser logs.
- Licence review for the model, training data, and any synthetic speech used.

Until every gate passes, the Status page reports the wake word as unavailable
and the Phase 6 status remains `BLOCKED`.
