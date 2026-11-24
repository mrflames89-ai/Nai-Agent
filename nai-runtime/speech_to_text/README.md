# Speech-to-Text Runtime (Phase 3)

Planned Whisper.cpp integration. Start with `base.en`, evaluate `small.en` after baseline measurements.

Interface must accept encoded audio plus a request ID, return transcript with confidence/latency metadata, and handle silence, noise, and microphone failures. Do not store raw audio by default.
