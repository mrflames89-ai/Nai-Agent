# Speech-to-Text Runtime (Phase 3)

Implemented with whisper.cpp Windows CPU release `b5907` (`whisper-cli.exe` reports version 1.9.6). The installer `scripts/setup_whisper.ps1` verifies the runtime ZIP and GGML model digests before use. Runtime and model weights are git-ignored under `third_party/whispercpp/`; no binaries or weights are committed. `base.en` is the default; `small.en` is installed but slower and slightly worse on the fixed fixture.

## Contract

The backend service accepts encoded audio plus request context and returns:

- `text`, `provider`, `model`, `language`
- `audio_duration_seconds`, `elapsed_ms`, `real_time_factor`

Providers are `whisper_cpp` (real local engine), `mock` (tests only), and `none` (disabled). Production rejects mock and none. Health checks report provider, model, availability, and a short detail string.

## Upload rules

- Authenticated user required; per-user rate limit and one-slot concurrency queue.
- `multipart/form-data` field `audio`, 16-bit PCM WAV only.
- MIME type, RIFF declared size, PCM format, duration (≤ 30 s), and byte size (≤ 12 MB) are validated.
- Short/truncated/interrupted uploads are rejected with explicit HTTP errors.
- Raw audio is never written to disk by the application or audit log; only provider/model/duration/RTF metadata is retained.

## Measured evidence

`scripts/evaluate_stt.py` uses `fixtures/stt_eval.json` and locally synthesized en-US speech. Latest report `reports/stt_evaluation.json`:

| Model | WER | Mean RTF | Noise WER | Silence |
| --- | --- | --- | --- | --- |
| `base.en` | 8.1% | 0.592 | 0.0% | `You` |
| `small.en` | 8.94% | 2.352 | 0.0% | `[BLANK_AUDIO]` |

`scripts/live_stt_check.py` passed 11/11 checks with real whisper.cpp → real Ollama; `reports/browser_phase3.json` records the browser pipeline. See root `TEST_REPORT.md` for commands and limitations.

## Limitations

- English-only models. Different human accents and non-English languages are not verified; only two en-US `System.Speech` voices were available.
- WER is for local TTS → STT, not human speech; number formats are sometimes normalized (`nine` → `9`).
- Silence can produce a short hallucinated token or `[BLANK_AUDIO]`; it is handled without an error but is not a "no speech" detector.
- Physical microphone permission was denied in the embedded verification browser; the remaining pipeline was verified with a synthetic local speech stream.
