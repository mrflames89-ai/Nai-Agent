# NAI Sesame CSM Adapter

Implements `nai-runtime/text_to_speech/base.py` around the official Sesame CSM repository in `third_party/csm/`.

## Honest status

Speech generation is **disabled**. `SesameAdapter.generate_speech()` raises `SesameNotVerifiedError` until the standalone official example passes SESAME-03. `check_health()` reports `not_verified`. No audio is fabricated.

## Files

- `adapter.py` — NAI-facing `TextToSpeechService` implementation.
- `client.py` — transport placeholder; wire format intentionally unspecified until the real engine API is confirmed.
- `configuration.py` — loopback-only service URL, timeout, model/checkpoint metadata.
- `audio_output.py` — WAV validation, duration measurement, and cleanup-safe temporary files.
- `exceptions.py` — adapter-specific errors.

## Integration sequence

1. Complete SESAME-02/03 (environment + official example).
2. Record actual generation API, sample rate, context format, and limitations.
3. Implement `client.py` against that verified API.
4. Enable `generate_speech()` with timeouts, correlation IDs, and audio cleanup.
5. Add backend audio endpoint and frontend playback controls (SESAME-05/06).
6. Benchmark before any production-ready claim (SESAME-07).

Do not edit `third_party/csm/` as part of NAI integration.
