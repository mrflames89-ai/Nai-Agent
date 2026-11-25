"""Repeatable local ASR evaluation on published NaijaVox-2.0 samples.

Run in the isolated NLP environment (not the backend venv):

    .venv-nlp/Scripts/python scripts/evaluate_nigerian_asr.py \
        --model-dir data/models/naijavox-2.0/<pinned-revision> \
        --samples-dir data/models/naijavox-2.0-samples/<pinned-revision>/audio_samples

The script verifies sample SHA-256 values, loads the model with
``local_files_only=True`` and ``trust_remote_code=False``, transcribes each
sample, and writes an honest report. Ten publisher samples are a smoke test,
not an acceptance metric. If any dependency, file, or inference step fails,
the report records the blocker and exits non-zero; no scores are invented.

No audio or transcript is sent to any external service.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import platform
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MANIFEST = ROOT / "fixtures" / "naijavox_samples.json"
DEFAULT_OUTPUT = ROOT / "reports" / "naijavox_evaluation.json"


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for chunk in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _normalise(text: str) -> str:
    # Lowercase + strip punctuation only. Diacritics are deliberately preserved.
    return " ".join(
        "".join(char for char in word if char.isalnum() or char.isspace())
        for word in text.lower().split()
    ).strip()


def _resource_snapshot() -> dict[str, Any]:
    info: dict[str, Any] = {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "processor": platform.processor(),
    }
    try:
        import psutil

        info["cpu_count_logical"] = psutil.cpu_count(logical=True)
        info["ram_total_gb"] = round(psutil.virtual_memory().total / 1024**3, 2)
        info["ram_available_gb"] = round(psutil.virtual_memory().available / 1024**3, 2)
    except Exception as exc:  # pragma: no cover - environment dependent
        info["resource_error"] = str(exc)
    try:
        import torch

        info["torch"] = torch.__version__
        info["cuda_available"] = torch.cuda.is_available()
        if torch.cuda.is_available():
            info["cuda_device"] = torch.cuda.get_device_name(0)
    except Exception as exc:  # pragma: no cover - environment dependent
        info["torch_error"] = str(exc)
    return info


def _load_audio(path: Path, target_rate: int) -> tuple[Any, float]:
    import numpy as np
    import soundfile as sf

    audio, rate = sf.read(str(path), dtype="float32", always_2d=True)
    if audio.shape[1] > 1:
        audio = audio.mean(axis=1)
    else:
        audio = audio[:, 0]
    duration = len(audio) / float(rate)
    if rate != target_rate:
        positions = np.linspace(0, len(audio) - 1, int(duration * target_rate))
        audio = np.interp(positions, np.arange(len(audio)), audio).astype(np.float32)
    return audio, duration


class _LocalProcessor:
    """Minimal processor shim for a publisher tokenizer rebuilt from tokenizer.json.

    Transformers 4.48's ``WhisperProcessor`` type-checks for the slow
    ``WhisperTokenizer`` and rejects the fast tokenizer built from the pinned
    ``tokenizer.json``. NAI only needs feature extraction plus token
    encode/decode, so this shim keeps those capabilities without changing
    installed package internals.
    """

    def __init__(self, feature_extractor: Any, tokenizer: Any) -> None:
        self.feature_extractor = feature_extractor
        self.tokenizer = tokenizer

    def __call__(self, *args: Any, **kwargs: Any) -> Any:
        return self.feature_extractor(*args, **kwargs)

    def decode(self, *args: Any, **kwargs: Any) -> str:
        return self.tokenizer.decode(*args, **kwargs)


def _load_processor(model_dir: Path) -> tuple[Any, str]:
    """Load the processor locally, rebuilding custom tokens if AutoProcessor drops them."""

    from transformers import (
        AutoProcessor,
        PreTrainedTokenizerFast,
        WhisperFeatureExtractor,
    )

    required = (
        "<|startoftranscript|>",
        "<|transcribe|>",
        "<|notimestamps|>",
        "<|en|>",
        "<|yo|>",
        "<|ha|>",
        "<|ig|>",
        "<|pcm|>",
    )
    try:
        processor = AutoProcessor.from_pretrained(
            str(model_dir), local_files_only=True, trust_remote_code=False
        )
        vocab = processor.tokenizer.get_vocab()
        if all(token in vocab for token in required):
            return processor, "auto"
    except Exception:
        # This publisher's tokenizer_config selects the slow WhisperTokenizer,
        # which needs vocab.json/merges.txt that are not part of the pinned
        # file set. Fall through to the documented tokenizer.json rebuild.
        pass

    # The publisher documents this fallback because the custom <|pcm|> / <|ig|>
    # tokens do not always survive a standard processor load. No network call
    # is made: tokenizer.json was downloaded and hashed by the manager.
    tokenizer_file = model_dir / "tokenizer.json"
    if not tokenizer_file.is_file():
        raise FileNotFoundError(f"Cannot rebuild tokenizer: {tokenizer_file} is missing")
    tokenizer = PreTrainedTokenizerFast(tokenizer_file=str(tokenizer_file))
    tokenizer.add_special_tokens(
        {"additional_special_tokens": [t for t in required if t not in tokenizer.get_vocab()]}
    )
    feature_extractor = WhisperFeatureExtractor.from_pretrained(
        str(model_dir), local_files_only=True
    )
    return _LocalProcessor(feature_extractor=feature_extractor, tokenizer=tokenizer), (
        "local_tokenizer_json_rebuild"
    )


def _transformers_major() -> int:
    import transformers

    return int(transformers.__version__.split(".", 1)[0])


def _load_local_model(model_dir: Path, dtype: Any) -> Any:
    """Load local weights only, using the exact dtype keyword for this version."""

    from transformers import AutoModelForSpeechSeq2Seq

    common = {
        "local_files_only": True,
        "trust_remote_code": False,
        "low_cpu_mem_usage": True,
    }
    # Transformers 5 renamed ``torch_dtype`` to ``dtype``. Passing the wrong
    # name can be silently absorbed into config kwargs on v4, so pick by major
    # version rather than relying on a TypeError fallback.
    key = "dtype" if _transformers_major() >= 5 else "torch_dtype"
    return AutoModelForSpeechSeq2Seq.from_pretrained(
        str(model_dir), **{key: dtype}, **common
    )


def _select_dtype(requested: str, device_type: str, report: dict[str, Any]) -> Any:
    """Choose a documented dtype; low-RAM CPU runs use float16 explicitly."""

    import torch

    available = report.get("resources", {}).get("ram_available_gb")
    if requested != "auto":
        dtype = {
            "float32": torch.float32,
            "float16": torch.float16,
            "bfloat16": torch.bfloat16,
        }[requested]
        report["dtype_selection"] = {
            "requested": requested,
            "reason": "explicit CLI request",
            "ram_available_gb_at_start": available,
        }
        return dtype

    if device_type == "cuda":
        report["dtype_selection"] = {
            "requested": requested,
            "reason": "CUDA baseline uses float16",
            "ram_available_gb_at_start": available,
        }
        return torch.float16

    # ~3.5 GB float32 weights did not fit in the <4 GB free RAM observed on
    # this host. Record the threshold and the observed value in the report.
    if isinstance(available, (int, float)) and available < 4.0:
        report["dtype_selection"] = {
            "requested": requested,
            "reason": "float16 because available RAM was below 4 GB at start",
            "ram_available_gb_at_start": available,
        }
        report["notes"].append(
            "float16 was selected automatically on CPU to fit constrained RAM; "
            "CPU float16 inference may be slower and results are a smoke test only."
        )
        return torch.float16

    report["dtype_selection"] = {
        "requested": requested,
        "reason": "float32 because at least 4 GB RAM was available at start",
        "ram_available_gb_at_start": available,
    }
    return torch.float32


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model-dir", type=Path, required=True)
    parser.add_argument("--samples-dir", type=Path, required=True)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    parser.add_argument("--output", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--device", choices=("cpu", "cuda"), default="cpu")
    parser.add_argument(
        "--dtype",
        choices=("auto", "float32", "float16", "bfloat16"),
        default="auto",
        help="auto uses float32 normally, or float16 when available RAM is below 4 GB",
    )
    parser.add_argument("--language", help="Optional single language code filter")
    parser.add_argument("--max-new-tokens", type=int, default=448)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report: dict[str, Any] = {
        "status": "BLOCKED",
        "generated_at": _utc_now(),
        "model_dir": str(args.model_dir.resolve()),
        "samples_dir": str(args.samples_dir.resolve()),
        "manifest": str(args.manifest.resolve()),
        "device_requested": args.device,
        "max_new_tokens_requested": args.max_new_tokens,
        "max_new_tokens_effective": args.max_new_tokens,
        "normalisation_policy": "strict=verbatim jiwer; normalised=lowercase, punctuation stripped, diacritics preserved",
        "reference_count": 0,
        "samples": [],
        "by_language": {},
        "overall": {},
        "resources": _resource_snapshot(),
        "notes": [
            "Ten publisher-provided samples: a smoke/qualitative check, not an acceptance benchmark.",
            "No external inference API or network transcription was used.",
            "A 'BLOCKED' status means no real inference completed; no scores are claimed.",
        ],
        "blockers": [],
    }

    try:
        manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
        samples = manifest["samples"]
        if args.language:
            samples = [item for item in samples if item["language"] == args.language]
        if not samples:
            raise ValueError("No samples selected")
        report["reference_count"] = len(samples)

        # Hash-check every fixture before touching the model.
        for item in samples:
            path = args.samples_dir / item["file"]
            if not path.is_file():
                raise FileNotFoundError(f"Missing sample: {path}")
            actual = _sha256(path)
            if actual != item["sha256"]:
                raise ValueError(f"SHA-256 mismatch for {item['file']}")

        import jiwer
        import torch
        device = torch.device("cuda" if args.device == "cuda" and torch.cuda.is_available() else "cpu")
        if args.device == "cuda" and device.type != "cuda":
            report["blockers"].append("CUDA was requested but is not available; used CPU.")
        dtype = _select_dtype(args.dtype, device.type, report)
        processor, tokenizer_source = _load_processor(args.model_dir.resolve())
        report["tokenizer_source"] = tokenizer_source
        model = _load_local_model(args.model_dir.resolve(), dtype).to(device)
        model.eval()
        report["model_loaded"] = True
        report["effective_device"] = str(device)
        report["dtype"] = str(dtype)

        # Follow the publisher's decoder prompt: <|startoftranscript|> plus the
        # language token, <|transcribe|> and <|notimestamps|>. If any custom token
        # is unavailable in the installed tokenizer, fall back to standard
        # generate and record that fact instead of silently changing the probe.
        language_tokens = {
            "en": "<|en|>",
            "yo": "<|yo|>",
            "ha": "<|ha|>",
            "ig": "<|ig|>",
            "pcm": "<|pcm|>",
        }
        decoder_mode = "standard_generate"
        try:
            vocab = processor.tokenizer.get_vocab()
            required = ("<|startoftranscript|>", "<|transcribe|>", "<|notimestamps|>")
            if all(token in vocab for token in required) and all(
                token in vocab for token in language_tokens.values()
            ):
                decoder_mode = "publisher_decoder_prompt"
        except Exception:
            pass
        report["decoder_mode"] = decoder_mode

        # This Transformers build counts the decoder prompt toward
        # max_target_positions. Keep the publisher's 448-position budget by
        # reducing max_new_tokens to 448 minus the four prompt tokens.
        max_new = args.max_new_tokens
        max_target = getattr(model.config, "max_target_positions", None)
        if isinstance(max_target, int) and decoder_mode == "publisher_decoder_prompt":
            prompt_len = 4
            cap = max_target - prompt_len
            if max_new > cap:
                report["max_new_tokens_effective"] = cap
                report["notes"].append(
                    f"max_new_tokens reduced from {max_new} to {cap}: this Transformers "
                    f"build counts the {prompt_len}-token decoder prompt inside the "
                    f"{max_target}-position budget."
                )
                max_new = cap

        for item in samples:
            path = args.samples_dir / item["file"]
            audio, duration = _load_audio(path, 16_000)
            batch = processor.feature_extractor(
                audio, sampling_rate=16_000, return_tensors="pt"
            )
            # Inputs must match the loaded dtype; float16 was selected on this
            # low-RAM CPU host, while the feature extractor returns float32.
            features = batch.input_features.to(device=device, dtype=dtype)
            attention_mask = None
            if hasattr(batch, "attention_mask") and batch["attention_mask"] is not None:
                attention_mask = batch["attention_mask"].to(device)
            started = time.perf_counter()
            with torch.no_grad():
                generate_kwargs: dict[str, Any] = {
                    "input_features": features,
                    "max_new_tokens": max_new,
                    "do_sample": False,
                    "pad_token_id": processor.tokenizer.eos_token_id,
                }
                if attention_mask is not None:
                    generate_kwargs["attention_mask"] = attention_mask
                if decoder_mode == "publisher_decoder_prompt":
                    vocab = processor.tokenizer.get_vocab()
                    prompt = torch.tensor(
                        [
                            [
                                vocab["<|startoftranscript|>"],
                                vocab[language_tokens[item["language"]]],
                                vocab["<|transcribe|>"],
                                vocab["<|notimestamps|>"],
                            ]
                        ],
                        device=device,
                    )
                    generate_kwargs["decoder_input_ids"] = prompt
                generated = model.generate(**generate_kwargs)
            elapsed = time.perf_counter() - started
            text = processor.tokenizer.decode(generated[0], skip_special_tokens=True).strip()
            reference = item["reference"]
            strict_wer = jiwer.wer(reference, text)
            normalised_wer = jiwer.wer(_normalise(reference), _normalise(text))
            try:
                strict_cer = jiwer.cer(reference, text)
            except AttributeError:
                strict_cer = None
            entry = {
                "file": item["file"],
                "language": item["language"],
                "sha256_verified": True,
                "duration_seconds": round(duration, 3),
                "inference_seconds": round(elapsed, 3),
                "real_time_factor": round(elapsed / duration, 3) if duration > 0 else None,
                "reference": reference,
                "hypothesis": text,
                "strict_wer": round(strict_wer, 4),
                "normalised_wer": round(normalised_wer, 4),
                "strict_cer": round(strict_cer, 4) if strict_cer is not None else None,
            }
            report["samples"].append(entry)

        by_language: dict[str, dict[str, Any]] = {}
        for item in report["samples"]:
            bucket = by_language.setdefault(
                item["language"], {"samples": 0, "wer_sum": 0.0, "normalised_sum": 0.0, "rtf_sum": 0.0}
            )
            bucket["samples"] += 1
            bucket["wer_sum"] += item["strict_wer"]
            bucket["normalised_sum"] += item["normalised_wer"]
            bucket["rtf_sum"] += item["real_time_factor"] or 0.0
        for language, bucket in by_language.items():
            count = bucket["samples"]
            report["by_language"][language] = {
                "samples": count,
                "strict_wer_mean": round(bucket["wer_sum"] / count, 4),
                "normalised_wer_mean": round(bucket["normalised_sum"] / count, 4),
                "mean_rtf": round(bucket["rtf_sum"] / count, 3),
                "acceptance_ready": False,
            }
        count = len(report["samples"])
        if count:
            report["overall"] = {
                "samples": count,
                "strict_wer_mean": round(sum(s["strict_wer"] for s in report["samples"]) / count, 4),
                "normalised_wer_mean": round(
                    sum(s["normalised_wer"] for s in report["samples"]) / count, 4
                ),
                "acceptance_ready": False,
            }
        report["status"] = "COMPLETED_SMOKE"
    except Exception as exc:
        report["blockers"].append(f"{type(exc).__name__}: {exc}")
    finally:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(
            json.dumps(report, indent=2, ensure_ascii=False, sort_keys=True) + "\n",
            encoding="utf-8",
        )

    print(f"status={report['status']} samples={len(report['samples'])} report={args.output}")
    for blocker in report["blockers"]:
        print(f"blocker={blocker}", file=sys.stderr)
    return 0 if report["status"] == "COMPLETED_SMOKE" else 1


if __name__ == "__main__":
    raise SystemExit(main())
