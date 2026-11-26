# Phase 6 — Wake-word evaluation procedure

This document defines how a wake-word model may produce evidence. It does not
provide a model or audio set, and no activation result is claimed yet.

## Isolated runtime

The backend remains on Python 3.15 and does not import ML runtimes. Wake-word
work uses an isolated Python 3.11 environment:

```powershell
.\scripts\setup_wakeword.ps1
.\.venv-wakeword\Scripts\python.exe scripts/check_wake_word_readiness.py --python .venv-wakeword\Scripts\python.exe
```

The setup script pins `numpy==1.26.4`, `onnxruntime==1.32.0`, and
`openwakeword==0.6.0`. It does not download a wake-word model.

## Required inputs

| Input | Requirement |
| --- | --- |
| Model | Local ONNX file with an exact source, revision, licence, and pinned SHA-256. A custom `hey nai` model is required; no pretrained phrase may be relabelled. |
| Positive set | WAV files containing the intended phrase, recorded from multiple speakers and rooms at 16 kHz/16-bit mono. |
| Negative set | WAV files without the phrase: conversation, music, noise, and silence from representative environments. |
| Threshold | Fixed before measurement and recorded in the report. |

Synthetic speech may be used for a pipeline smoke test, but it is not evidence
of real-world activation or false-alarm performance.

## Measurement command

```powershell
.\.venv-wakeword\Scripts\python.exe scripts/evaluate_wake_word.py `
  --model-path data/models/openwakeword/hey_nai.onnx `
  --expected-sha256 <pinned-sha256> `
  --positive-dir data/evaluation/wake_word/positive `
  --negative-dir data/evaluation/wake_word/negative `
  --threshold 0.5 `
  --output reports/wake_word_evaluation.json
```

The evaluator verifies the model hash, reads local WAV files in memory, feeds
80 ms frames to openWakeWord, and records per-clip hashes, durations, scores,
detections, activation rate with a Wilson 95% interval, false activations per
hour, and frame latency. It writes `capability_claimed=false`: a human must
review the evidence and update phase status separately.

The evaluator does not install packages, download models, open a microphone,
persist audio, or send audio to any external service. If any gate fails, it
writes a report with `measurement_complete=false` and exits non-zero.

## Acceptance gates

- Pinned model hash matches; source, revision, and licence are documented.
- Both positive and negative sets are non-empty and all clips are valid 16 kHz
  16-bit mono PCM WAV.
- Activation rate and false activations per hour are measured locally on real
  audio, with sample counts and intervals.
- No raw audio, transcript, or filename enters an audit record or external
  request.
- The threshold and runtime versions are recorded with the result.

Until these gates pass, Phase 6 remains BLOCKED.
