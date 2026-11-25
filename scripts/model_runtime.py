"""Audited no-shell runtime probe for managed models.

This module is invoked only by ``scripts/manage_models.py`` with an explicit
argv (never through a shell). It accepts a fixed set of artefact ids and never
imports code, reads configuration, or runs hooks from a downloaded repository.

``load`` initialises a locally-stored model in an isolated interpreter and runs
a small deterministic inference probe; it then exits. ``unload`` is stateless:
there is no long-lived serving process owned by this probe, so it reports that
fact honestly. This is not a model server and must not be described as one.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

# Only these exact ids are accepted; the model directory is supplied by the
# manager and is always inside the managed root.
_ALLOWED = frozenset({"naijavox-2.0", "naijavox-2.0-samples"})
_MODEL_IDS = frozenset({"naijavox-2.0"})


def _peek(action: str, artifact_id: str, directory: Path) -> dict[str, object]:
    if artifact_id not in _ALLOWED:
        raise ValueError(f"Artefact {artifact_id!r} is not allowed in the runtime probe")
    if not directory.is_dir():
        raise FileNotFoundError(f"Managed model directory is missing: {directory}")
    result: dict[str, object] = {
        "action": action,
        "artifact": artifact_id,
        "directory": str(directory),
        "trust_remote_code": False,
        "network_access": "disabled via local_files_only",
    }
    if action == "unload":
        result.update(
            {
                "stateless": True,
                "detail": (
                    "The probe holds no long-lived model process; no server worker was stopped."
                ),
            }
        )
        return result
    if artifact_id not in _MODEL_IDS:
        result.update({"loaded": False, "detail": "No runtime initialisation required."})
        return result

    import numpy as np
    import torch
    from transformers import AutoModelForSpeechSeq2Seq

    from evaluate_nigerian_asr import _load_processor

    started = time.perf_counter()
    dtype = torch.float32
    processor, _ = _load_processor(directory)
    common = {
        "local_files_only": True,
        "trust_remote_code": False,
        "low_cpu_mem_usage": True,
    }
    import transformers

    key = "dtype" if int(transformers.__version__.split(".", 1)[0]) >= 5 else "torch_dtype"
    model = AutoModelForSpeechSeq2Seq.from_pretrained(
        str(directory), **{key: dtype}, **common
    )
    model.eval()
    sample_rate = 16_000
    dummy = np.zeros(sample_rate, dtype=np.float32)
    inputs = processor(dummy, sampling_rate=sample_rate, return_tensors="pt")
    with torch.no_grad():
        generated = model.generate(**inputs, max_new_tokens=8, do_sample=False)
    text = processor.batch_decode(generated, skip_special_tokens=True)[0]
    result.update(
        {
            "loaded": True,
            "elapsed_ms": round((time.perf_counter() - started) * 1000, 2),
            "dtype": str(dtype),
            "device": str(next(model.parameters()).device),
            "probe_output": text,
            "probe_input": "1 second of silence (deterministic; not a speech-quality result)",
        }
    )
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("load", "unload"))
    parser.add_argument("artifact_id")
    parser.add_argument("directory", type=Path)
    args = parser.parse_args(argv)
    try:
        result = _peek(args.action, args.artifact_id, args.directory.resolve())
    except Exception as exc:  # reported to the CLI as a failed probe, never a capability pass
        print(json.dumps({"error": f"{type(exc).__name__}: {exc}"}), file=sys.stderr)
        return 1
    print(json.dumps(result, ensure_ascii=False, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
