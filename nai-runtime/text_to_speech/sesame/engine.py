"""Access to the pinned, unmodified CSM engine in third_party/csm.

Import this module only inside the isolated .venv-sesame runtime. It requires
CUDA, the pinned upstream checkout, and locally cached model weights. Nothing
here downloads weights implicitly; hf_hub_download uses the local HF cache and
is reached only from the explicit evaluator/service paths.
"""

from __future__ import annotations

import os
import sys
import tempfile
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]
CSM_DIR = REPO_ROOT / "third_party" / "csm"
os.environ.setdefault("NO_TORCH_COMPILE", "1")

# Verbatim upstream conversational_a prompt text from third_party/csm/run_csm.py.
PROMPT_TEXT = (
    "like revising for an exam I'd have to try and like keep up the momentum because I'd "
    "start really early I'd be like okay I'm gonna start revising now and then like "
    "you're revising for ages and then I just like start losing steam I didn't do that "
    "for the exam we had recently to be fair that was a more of a last minute scenario "
    "but like yeah I'm trying to like yeah I noticed this yesterday that like Mondays I "
    "sort of start the day with this not like a panic but like a"
)


def _csm() -> dict[str, Any]:
    """Import upstream modules lazily so health/gate code works without torch."""

    if str(CSM_DIR) not in sys.path:
        sys.path.insert(0, str(CSM_DIR))
    import torch
    import torchaudio
    from generator import Segment, load_csm_1b
    from huggingface_hub import hf_hub_download

    return {
        "torch": torch,
        "torchaudio": torchaudio,
        "Segment": Segment,
        "load_csm_1b": load_csm_1b,
        "hf_hub_download": hf_hub_download,
    }


def require_cuda() -> str:
    """Return the CUDA device name, or fail closed when no CUDA device exists."""

    modules = _csm()
    torch = modules["torch"]
    if not torch.cuda.is_available():
        raise RuntimeError("CUDA GPU required; torch reports no available CUDA device")
    return str(torch.cuda.get_device_name(0))


def load_generator(device: str = "cuda") -> Any:
    require_cuda()
    return _csm()["load_csm_1b"](device)


def build_context(generator: Any) -> list[Any]:
    """Prepare the upstream conversational_a speaker prompt at the model rate."""

    modules = _csm()
    torchaudio = modules["torchaudio"]
    Segment = modules["Segment"]
    prompt_path = modules["hf_hub_download"](
        repo_id="sesame/csm-1b", filename="prompts/conversational_a.wav"
    )
    audio, sample_rate = torchaudio.load(prompt_path)
    audio = audio.squeeze(0)
    audio = torchaudio.functional.resample(
        audio, orig_freq=sample_rate, new_freq=generator.sample_rate
    )
    return [Segment(text=PROMPT_TEXT, speaker=0, audio=audio)]


def synthesize_wav(
    generator: Any,
    context: list[Any],
    text: str,
    *,
    max_audio_length_ms: int = 10_000,
) -> bytes:
    """Generate one utterance and return PCM WAV bytes; no audio is persisted."""

    modules = _csm()
    torchaudio = modules["torchaudio"]
    audio = generator.generate(
        text=text,
        speaker=0,
        context=context,
        max_audio_length_ms=max_audio_length_ms,
    )
    with tempfile.TemporaryDirectory(prefix="nai-sesame-") as directory:
        path = Path(directory) / "speech.wav"
        torchaudio.save(str(path), audio.unsqueeze(0).cpu(), generator.sample_rate)
        return path.read_bytes()
