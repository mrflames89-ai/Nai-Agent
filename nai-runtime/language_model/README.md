# Language Model Runtime

The active runtime-neutral abstraction is `backend/app/services/ai/base.py`, with an Ollama adapter and an offline mock provider. This directory is reserved for future runtime-specific adapters (e.g. a dedicated llama.cpp process) so the gateway stays provider-independent.
