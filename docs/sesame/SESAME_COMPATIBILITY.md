# Sesame CSM — Repository and Compatibility Findings

_Inspected 2026-11-24. This document records facts from the official repository and local checks. It does not claim that Sesame works on this machine._

## Source

- Official repository: https://github.com/SesameAILabs/csm
- Website: https://www.sesame.com/
- Local isolated checkout: `third_party/csm/`
- Pinned commit: `daed31e6d42cf71873999075de204fa37d2acec3`
- Commit date: 2025-05-27
- Default branch: `main`
- Code licence: Apache-2.0 (`third_party/csm/LICENSE`)
- Local clone method: `git clone https://github.com/SesameAILabs/csm.git third_party/csm`

The checkout is kept isolated. NAI code lives in `nai-runtime/text_to_speech/sesame/` and must not be mixed into `third_party/csm/`.

## Files inspected

`README.md`, `requirements.txt`, `LICENSE`, `generator.py`, `models.py`, `run_csm.py`, `watermarking.py`, `setup.py`.

## Dependencies from official `requirements.txt`

```text
torch==2.4.0
torchaudio==2.4.0
tokenizers==0.21.0
transformers==4.49.0
huggingface_hub==0.28.1
moshi==0.2.2
torchtune==0.4.0
torchao==0.9.0
silentcipher @ git+https://github.com/SesameAILabs/silentcipher@master
```

## Official requirements

- CUDA-compatible GPU.
- Tested with CUDA 12.4 and 12.6; other versions may work.
- Python 3.10 recommended; newer versions "may be fine" (not guaranteed).
- ffmpeg may be required for some audio operations.
- Access required to gated Hugging Face models:
  - `meta-llama/Llama-3.2-1B`
  - `sesame/csm-1b` (release notes also reference `sesame/csm_1b`)
- Setup requires `huggingface-cli login`.
- Disable lazy compilation in Mimi with `NO_TORCH_COMPILE=1`.

## Windows-specific notes

- Official README states `triton` cannot be installed on Windows; use `triton-windows`.
- No NVIDIA GPU or CUDA toolkit was detected locally.
- ffmpeg is not installed locally.
- Only Python 3.15 is installed, while the project pins older PyTorch/transformers versions. Compatibility must be tested in a separate environment; do not silently substitute dependency versions.

## Model and voice facts

- CSM is a speech-generation model using a Llama backbone and Mimi audio codes.
- It does **not** generate text; NAI must use a separate LLM.
- The open model is a base model, not fine-tuned to a specific identity.
- Context/voice conditioning uses `Segment` objects with prior text, speaker ID, and audio. Any voice adaptation requires rights and explicit consent.
- Official FAQ warns that non-English performance is likely poor. This directly affects the Nigerian language roadmap: Sesame must not be assumed to support Yoruba, Hausa, Igbo, or Pidgin.

## Sprint 2 investigation — alternative execution environments (2026-11-24)

The official repository README and Hugging Face documentation were re-checked. No CUDA-dependent package was installed into the NAI backend environment.

- **Native Transformers support:** CSM has been available in Hugging Face Transformers since `4.52.1`. The documented path uses `AutoProcessor` + `CsmForConditionalGeneration.from_pretrained("sesame/csm-1b", device_map="auto")`, `output_audio=True`, and `processor.save_audio(...)`. This is an alternative to the pinned `generator.py` runtime and does not follow the repository's `requirements.txt` pin of `transformers==4.49.0`.
- **Model card:** `https://huggingface.co/sesame/csm-1b` displays `License: apache-2.0` and a `pipeline("text-to-speech", model="sesame/csm-1b")` example. It is marked as a Transformers/Safetensors/English text-to-audio model. Authentication was not attempted, so weight-download availability remains unverified.
- **Gated dependency avoidance:** The pinned repository example requires `meta-llama/Llama-3.2-1B` (gated). The Transformers integration loads `sesame/csm-1b` directly and documents Mimi as the codec, so it may avoid a separate Llama download. This is a hypothesis to verify during SESAME-02, not a confirmed fact.
- **Other documented environment:** Sesame hosts a public Hugging Face Space (`sesame/csm-1b`) for testing generation. It is hosted, not local, so it cannot satisfy NAI's local-inference requirement; it is useful only as a reference for expected output.
- **Performance features:** The Transformers docs show CUDA graphs / compilation for speed and batched inference. These are CUDA-oriented and therefore unavailable on this host.
- **Windows note retained:** The pinned repository still requires `triton-windows` in place of `triton`, and `ffmpeg` may be needed. Neither has been installed.

Decision: keep the same isolation boundary. Any Sesame experiment must use a separate Python 3.10 environment outside `.venv`, and the NAI adapter stays non-generating until SESAME-03 passes.

## Readiness diagnostic (executed 2026-11-25)

Command:

```powershell
.\.venv\Scripts\python.exe scripts/check_sesame_readiness.py
```

Report: `reports/sesame_readiness.json`. Result: `acceptance_ready=false`, `generation_enabled=false`, 6 blockers.

| Check | Result |
| --- | --- |
| Pinned checkout | PASS (`daed31e6d42cf71873999075de204fa37d2acec3`) |
| NVIDIA/CUDA GPU | BLOCK (`nvidia-smi` not found) |
| Python | BLOCK (3.15.1; recommended 3.10) |
| Hugging Face token | BLOCK (not configured; only a boolean is recorded) |
| `sesame/csm-1b` cache | BLOCK (not downloaded) |
| Isolated environment | BLOCK (`.venv-sesame` absent) |
| ffmpeg | BLOCK (not on PATH) |

This diagnostic does not install dependencies, download weights, run the official example, or generate audio. It exists to make the blockers explicit and keep the adapter non-generating.

## Local status

| Check | Result |
| --- | --- |
| Repository cloned | Yes, pinned commit above |
| Readiness diagnostic executed | Yes; 6 blockers in `reports/sesame_readiness.json` |
| Requirements reviewed | Yes |
| Licence reviewed | Apache-2.0 code; `sesame/csm-1b` model card displays Apache-2.0 |
| Model weights downloaded | No |
| Hugging Face access configured | No |
| Isolated environment installed | No |
| Alternative Transformers path documented | Yes (Transformers >= 4.52.1; untested here) |
| Official `python run_csm.py` executed | **No** |
| Sample speech generated | No |
| Latency/resource measurements | No |

## Next actions (SESAME-02/03)

1. Decide whether to provision a CUDA GPU host or run a documented CPU-only experiment with realistic expectations.
2. Create a separate Python 3.10 environment (not the NAI backend venv) and install the pinned requirements, using `triton-windows` on Windows.
3. Configure Hugging Face access for both gated models.
4. Install ffmpeg if required.
5. Run the official example, record command/output, and only then start SESAME-04 adapter work.
