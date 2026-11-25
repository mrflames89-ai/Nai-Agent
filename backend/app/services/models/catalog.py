"""Allow-listed model catalogue.

Nothing outside this module may be downloaded or executed. Every downloadable
file is pinned to an exact Hugging Face commit and, where the publisher
provided one, an exact SHA-256. Research-only or gated artefacts are listed for
transparency but are deliberately marked BLOCKED and have no downloadable
files.

This is a discovery/evaluation catalogue, not a claim that any listed model
works on Nigerian speech. Capability status is recorded separately from file
hash verification.
"""

from __future__ import annotations

from dataclasses import dataclass

# Only these hosts may ever be contacted by the model manager. The host check
# is a second barrier after the exact-URL allow-list below.
ALLOWED_DOWNLOAD_HOSTS = frozenset({"huggingface.co"})

INSTALL_NOT_DOWNLOADED = "NOT_DOWNLOADED"
INSTALL_DOWNLOADED = "DOWNLOADED"
INSTALL_REMOVED = "REMOVED"
INSTALL_BLOCKED = "BLOCKED"

VERIFY_UNVERIFIED = "UNVERIFIED"
VERIFY_FILE_HASHES = "FILE_HASHES_VERIFIED"
VERIFY_FILE_INTEGRITY = "FILE_INTEGRITY_VERIFIED"  # size-only for unpinned files
VERIFY_CAPABILITY = "CAPABILITY_VERIFIED"
VERIFY_BLOCKED = "BLOCKED"

# Artefacts with a non-commercial, gated, or custom licence must never be
# fetched by an automated manager, even if a public URL happens to exist.
BLOCKED_LICENSE_MARKERS = ("non-commercial", "research only", "custom", "gated")


@dataclass(frozen=True, slots=True)
class ArtifactFile:
    filename: str
    size_bytes: int | None
    sha256: str | None

    @property
    def is_hash_pinned(self) -> bool:
        return bool(self.sha256)


@dataclass(frozen=True, slots=True)
class ModelArtifact:
    id: str
    name: str
    provider: str
    identifier: str
    version: str
    task: str
    languages: tuple[str, ...]
    source: str
    license: str
    size_bytes: int | None
    ram_gb: float | None
    gpu_required: bool
    install_status: str
    verification_status: str
    limitations: str
    files: tuple[ArtifactFile, ...] = ()
    runtime: str = "none"
    dependency_spec: str = ""

    @property
    def downloadable(self) -> bool:
        return bool(self.files) and self.install_status != INSTALL_BLOCKED

    @property
    def all_files_hash_pinned(self) -> bool:
        return bool(self.files) and all(item.is_hash_pinned for item in self.files)

    def file_url(self, filename: str) -> str:
        """Return the one exact URL permitted for this file."""

        for item in self.files:
            if item.filename == filename:
                return (
                    f"https://huggingface.co/{self.identifier}/resolve/"
                    f"{self.version}/{filename}"
                )
        raise KeyError(f"{filename} is not in the allow-list for {self.id}")

    def as_dict(self) -> dict[str, object]:
        """Every registry field required by the Phase 11 tracking policy."""

        return {
            "id": self.id,
            "name": self.name,
            "provider": self.provider,
            "identifier": self.identifier,
            "version": self.version,
            "task": self.task,
            "languages": list(self.languages),
            "source": self.source,
            "license": self.license,
            "size_bytes": self.size_bytes,
            "ram_gb": self.ram_gb,
            "gpu_required": self.gpu_required,
            "install_status": self.install_status,
            "verification_status": self.verification_status,
            "limitations": self.limitations,
            "runtime": self.runtime,
            "dependency_spec": self.dependency_spec,
            "file_count": len(self.files),
            "hashed_file_count": sum(1 for item in self.files if item.is_hash_pinned),
        }


_NAIJAVOX_FILES = (
    ArtifactFile("config.json", 1225, None),
    ArtifactFile("generation_config.json", 203, None),
    ArtifactFile("preprocessor_config.json", 340, None),
    ArtifactFile("processor_config.json", 410, None),
    ArtifactFile("tokenizer.json", 3931010, None),
    ArtifactFile("tokenizer_config.json", 2069, None),
    ArtifactFile(
        "model.safetensors",
        3_087_136_096,
        "7d026e7088605bf2cfa35c8e00985ab4284f6a02ef29e80c2d2465556a6309f7",
    ),
)

_NAIJAVOX_SAMPLES = (
    ("yoruba_sample1.wav", 841004, "906eb0f116939eda36a1a8e0930ec403a96a0b6cf38dd0c14b6e05767a213b8e"),
    ("yoruba_sample2.wav", 301484, "55c5adb09b5941a582a8662cdc45065cd6de1ebfe7dd4c52624b19e69026a058"),
    ("hausa_sample1.wav", 606764, "0e86548cd2e64bf2f2008580c62df35e294fa356a3cb66e12bcc37d4c759599e"),
    ("hausa_sample2.wav", 470444, "ab0e467b022b628cdc05d9d5ec7a98627c45e0ba170883cee7a4b81a6bbaa962"),
    ("igbo_sample1.wav", 341804, "3bd92b44791ef7bbf26d6a96a321ef141e68d453b478b1385ea1f6fbb4854892"),
    ("igbo_sample2.wav", 263084, "ad82836fbbd8f68e9841cdf727795099794da14df3bf136880886641852480ac"),
    ("english_sample1.wav", 800044, "b3048315a95f98985e31931a00d51ff290c070ebc0535934f5badfd6ac9a99b9"),
    ("english_sample2.wav", 158424, "ead0871af035f9eb54f353a62732dc4179ba1875f925c640a7bae868117bc031"),
    ("pidgin_sample1.wav", 185900, "35d76258b77a840c166d698696d08144e2e1ac9ca1f28c738a1b42f636ff47e4"),
    ("pidgin_sample2.wav", 146696, "ab4717b222a5fe7fd85faf655ff9f5cacf140f56970045597b8e3b3dc8f21853"),
)

_SAMPLE_FILES = tuple(
    ArtifactFile(f"audio_samples/{name}", size, sha) for name, size, sha in _NAIJAVOX_SAMPLES
)


CATALOG: dict[str, ModelArtifact] = {
    "naijavox-2.0": ModelArtifact(
        id="naijavox-2.0",
        name="NaijaVox-2.0",
        provider="huggingface",
        identifier="Axiveri/NaijaVox-2.0",
        version="22b94de94e59419cc9d6e25e6eaeceb1f1c42d00",
        task="asr",
        languages=("en", "pcm", "yo", "ha", "ig"),
        source="https://huggingface.co/Axiveri/NaijaVox-2.0",
        license="apache-2.0",
        size_bytes=3_087_136_096,
        ram_gb=3.5,
        gpu_required=False,
        install_status=INSTALL_NOT_DOWNLOADED,
        verification_status=VERIFY_UNVERIFIED,
        limitations=(
            "Whisper-large-v3 LoRA merge; no published int8/ggml build; CPU latency high; "
            "published WERs are self-reported on 50 samples/language and are not local results; "
            "training-data licences must be reviewed separately."
        ),
        files=_NAIJAVOX_FILES,
        runtime="isolated-nlp-env",
        dependency_spec="torch==2.15.0; transformers==4.48.3; protobuf==7.36.2; accelerate==1.16.0; soundfile==0.14.0; jiwer==4.0.0",
    ),
    "naijavox-2.0-samples": ModelArtifact(
        id="naijavox-2.0-samples",
        name="NaijaVox-2.0 published audio samples",
        provider="huggingface",
        identifier="Axiveri/NaijaVox-2.0",
        version="22b94de94e59419cc9d6e25e6eaeceb1f1c42d00",
        task="eval_fixture",
        languages=("en", "pcm", "yo", "ha", "ig"),
        source="https://huggingface.co/Axiveri/NaijaVox-2.0/tree/main/audio_samples",
        license="apache-2.0 (publisher notice; underlying dataset terms still apply)",
        size_bytes=sum(item.size_bytes or 0 for item in _SAMPLE_FILES),
        ram_gb=None,
        gpu_required=False,
        install_status=INSTALL_NOT_DOWNLOADED,
        verification_status=VERIFY_UNVERIFIED,
        limitations=(
            "Ten published samples, two per language. Too small for an acceptance metric; "
            "used only for an honest smoke/qualitative transcription check."
        ),
        files=_SAMPLE_FILES,
    ),
    "whisper-large-v3": ModelArtifact(
        id="whisper-large-v3",
        name="Whisper large-v3",
        provider="huggingface",
        identifier="openai/whisper-large-v3",
        version="not pinned",
        task="asr",
        languages=("en", "yo", "ha"),
        source="https://huggingface.co/openai/whisper-large-v3",
        license="apache-2.0",
        size_bytes=3_087_130_976,
        ram_gb=4.0,
        gpu_required=False,
        install_status=INSTALL_NOT_DOWNLOADED,
        verification_status=VERIFY_UNVERIFIED,
        limitations="No native Igbo or Pidgin token; low-resource and accent hallucination risk.",
    ),
    "whisper-large-v3-turbo": ModelArtifact(
        id="whisper-large-v3-turbo",
        name="Whisper large-v3-turbo",
        provider="huggingface",
        identifier="openai/whisper-large-v3-turbo",
        version="not pinned",
        task="asr",
        languages=("en", "yo", "ha"),
        source="https://huggingface.co/openai/whisper-large-v3-turbo",
        license="mit",
        size_bytes=1_617_824_864,
        ram_gb=2.5,
        gpu_required=False,
        install_status=INSTALL_NOT_DOWNLOADED,
        verification_status=VERIFY_UNVERIFIED,
        limitations="Decoder pruned 32→4 layers; no native Igbo/Pidgin; minor quality loss per card.",
    ),
    "qwen3-4b": ModelArtifact(
        id="qwen3-4b",
        name="Qwen3 4B (Q4_K_M via Ollama)",
        provider="ollama",
        identifier="qwen3:4b",
        version="359d7dd4bcda",
        task="llm",
        languages=("en",),
        source="https://ollama.com/library/qwen3",
        license="apache-2.0",
        size_bytes=2_500_000_000,
        ram_gb=3.0,
        gpu_required=False,
        install_status="INSTALLED",
        verification_status=VERIFY_CAPABILITY,
        limitations=(
            "Real Ollama inference verified for English; published language list excludes all five "
            "Phase 11 target varieties. Tool calling verified only in earlier local flows."
        ),
    ),
    "n-atlas-8b": ModelArtifact(
        id="n-atlas-8b",
        name="N-ATLaS 8B",
        provider="huggingface",
        identifier="NCAIR1/N-ATLaS",
        version="not pinned",
        task="llm",
        languages=("en", "ha", "yo", "ig"),
        source="https://huggingface.co/NCAIR1/N-ATLaS",
        license="custom research license (non-enterprise, 1000-user cap, attribution/share-alike)",
        size_bytes=16_077_766_296,
        ram_gb=16.1,
        gpu_required=False,
        install_status=INSTALL_BLOCKED,
        verification_status=VERIFY_BLOCKED,
        limitations=(
            "Gated; custom licence blocks unqualified commercial use; limited code-switching per card; "
            "no official Ollama entry; community GGUF provenance unverified."
        ),
    ),
    "llamax3-8b": ModelArtifact(
        id="llamax3-8b",
        name="LLaMAX3-8B",
        provider="huggingface",
        identifier="LLaMAX/LLaMAX3-8B",
        version="not pinned",
        task="llm",
        languages=("en", "ha", "ig", "yo"),
        source="https://huggingface.co/LLaMAX/LLaMAX3-8B",
        license="mit",
        size_bytes=None,
        ram_gb=8.0,
        gpu_required=False,
        install_status=INSTALL_BLOCKED,
        verification_status=VERIFY_UNVERIFIED,
        limitations="No Nigerian Pidgin; no verified official GGUF/Ollama build; not evaluated on this host.",
    ),
    "sesame-csm-1b": ModelArtifact(
        id="sesame-csm-1b",
        name="Sesame CSM 1B",
        provider="github",
        identifier="SesameAILabs/csm @ sesame/csm-1b",
        version="daed31e6d42cf71873999075de204fa37d2acec3",
        task="tts",
        languages=("en",),
        source="https://github.com/SesameAILabs/csm",
        license="apache-2.0 (code); checkpoint terms require review",
        size_bytes=None,
        ram_gb=None,
        gpu_required=True,
        install_status=INSTALL_BLOCKED,
        verification_status=VERIFY_BLOCKED,
        limitations=(
            "Isolated in third_party/csm and non-generating; no CUDA, no weights, no HF token, "
            "no ffmpeg, no isolated env. SESAME-02/03 blocked."
        ),
    ),
    "murivo-hausa-21m": ModelArtifact(
        id="murivo-hausa-21m",
        name="Murivo TTS 21M Hausa",
        provider="huggingface",
        identifier="samuelolubukun/murivo-tts-21m-hausa",
        version="not pinned",
        task="tts",
        languages=("ha",),
        source="https://huggingface.co/samuelolubukun/murivo-tts-21m-hausa",
        license="apache-2.0",
        size_bytes=41_853_855,
        ram_gb=0.5,
        gpu_required=False,
        install_status=INSTALL_BLOCKED,
        verification_status=VERIFY_UNVERIFIED,
        limitations=(
            "CPU-friendly Apache-2.0 Hausa candidate; quality is model-card self-report only; "
            "no speech has been generated or evaluated locally."
        ),
    ),
    "mms-tts-yor-pcm": ModelArtifact(
        id="mms-tts-yor-pcm",
        name="MMS-TTS Yoruba / Pidgin",
        provider="huggingface",
        identifier="facebook/mms-tts-yor, facebook/mms-tts-pcm",
        version="not pinned",
        task="tts",
        languages=("yo", "pcm"),
        source="https://huggingface.co/facebook/mms-tts-yor",
        license="cc-by-nc-4.0",
        size_bytes=145_231_352,
        ram_gb=0.4,
        gpu_required=False,
        install_status=INSTALL_BLOCKED,
        verification_status=VERIFY_UNVERIFIED,
        limitations="Non-commercial; legacy VITS quality; no local generated audio evaluated.",
    ),
    "wazobia-voice": ModelArtifact(
        id="wazobia-voice",
        name="WazobiaVoice",
        provider="huggingface",
        identifier="Axiveri/WazobiaVoice",
        version="not pinned",
        task="tts",
        languages=("en", "pcm", "yo", "ha", "ig"),
        source="https://huggingface.co/Axiveri/WazobiaVoice",
        license="custom Axiveri research licence (non-commercial)",
        size_bytes=3_200_000_000,
        ram_gb=4.0,
        gpu_required=True,
        install_status=INSTALL_BLOCKED,
        verification_status=VERIFY_BLOCKED,
        limitations="Gated; non-commercial; Yoruba tonal issues documented by publisher; no local audio.",
    ),
}


def get_artifact(artifact_id: str) -> ModelArtifact:
    try:
        return CATALOG[artifact_id]
    except KeyError as exc:
        raise KeyError(f"Unknown model artefact: {artifact_id}") from exc


def is_source_allowed(url: str) -> bool:
    """True only for an exact URL pinned in the catalogue."""

    from urllib.parse import urlsplit

    parts = urlsplit(url)
    if parts.scheme != "https" or parts.hostname not in ALLOWED_DOWNLOAD_HOSTS:
        return False
    return any(
        artifact.file_url(item.filename) == url
        for artifact in CATALOG.values()
        for item in artifact.files
    )
