# Phase 11 — Secure model management

Model acquisition is an **operator action**, not a browser action. The HTTP API
exposes read-only model status plus admin-only verify/remove/load/unload;
downloads are performed by `scripts/manage_models.py`.

## Threat model and controls

| Risk | Control |
| --- | --- |
| Arbitrary repository URLs | Exact URL allow-list in `backend/app/services/models/catalog.py`; HTTPS host restriction to `huggingface.co`; `plan()` prints every URL before download. |
| Tag/branch drift | Every downloadable artefact is pinned to an immutable Hugging Face commit SHA. `not pinned` artefacts are not downloadable. |
| Corrupt or altered weights | Publisher SHA-256 checked during download and again on `verify`; every file is size-checked. The SHA-256 observed at install time is also recorded, so same-size edits are detected even when the publisher supplied no hash. Hash failure sets `BLOCKED`. Files without a publisher hash are reported as `FILE_INTEGRITY_VERIFIED`, never `FILE_HASHES_VERIFIED`. |
| Unexpected disk exhaustion | Free-space pre-flight checking `NAI_MODEL_MIN_FREE_BYTES`; per-file and total byte ceilings from `NAI_MODEL_MAX_DOWNLOAD_BYTES`. |
| Unbounded downloads | Streaming write with byte counter; partial files are removed on any failure; atomic rename on success. |
| Path traversal on removal | Removal only under `<model_root>/<id>/<revision>` with `is_relative_to` enforcement. |
| Repository code execution | No `trust_remote_code`, no `pip install` from a model repo, no shell=True, no hooks from downloaded files. The runtime runner has a fixed artefact allow-list and fixed argv. |
| Capability overclaim | Hash verification and capability verification are separate states. `mark-verified` requires a report with `COMPLETED_SMOKE`, real samples, and no blockers; download success never changes capability status. The NaijaVox smoke completed but failed WER/latency acceptance, so `mark-verified` was deliberately not run. |
| Model files in git | `data/` and `.venv-nlp/` are git-ignored; no weights, audio, or state files are committed. |
| Unauthenticated control | Read status requires a session; verify/remove/load/unload require `require_admin`. |

## On-disk layout

```
data/models/
  state.json                         # install/verification state (no secrets)
  naijavox-2.0/
    <pinned-revision>/
      config.json
      model.safetensors
      ...
  naijavox-2.0-samples/
    <pinned-revision>/audio_samples/*.wav
```

`state.json` records install status, verification status, file hashes, load
flag, and an update timestamp. It is local runtime data and is not committed.

## CLI

Global options may appear before or after the subcommand.

```powershell
# Inspect without network access
.\.venv\Scripts\python.exe scripts/manage_models.py status
.\.venv\Scripts\python.exe scripts/manage_models.py plan naijavox-2.0

# Explicit confirmation is required for mutating actions
.\.venv\Scripts\python.exe scripts/manage_models.py install naijavox-2.0 --yes
.\.venv\Scripts\python.exe scripts/manage_models.py verify naijavox-2.0

# Load/unload use an explicitly supplied isolated interpreter and a fixed argv
.\.venv\Scripts\python.exe scripts/manage_models.py load naijavox-2.0 `
  --runtime-python .venv-nlp/Scripts/python.exe

.\.venv\Scripts\python.exe scripts/manage_models.py unload naijavox-2.0
.\.venv\Scripts\python.exe scripts/manage_models.py remove naijavox-2.0 --yes

# Only after a real evaluation report exists
.\.venv\Scripts\python.exe scripts/manage_models.py mark-verified naijavox-2.0 reports/naijavox_evaluation.json
```

`install` is safe to re-run: files already present with matching size, publisher
hash (where available), and observed hash are skipped rather than downloaded
again. This allowed the small config files to be restored without pulling the
3 GB weight a second time.

`load` is a stateless capability probe: it initialises the model in an isolated
process, runs a deterministic silence inference, and exits. It is **not** a
long-lived model server. `unload` reports that no persistent worker exists.
The backend LLM provider is unchanged: Ollama remains server-side/loopback.

## HTTP surface

| Endpoint | Access | Effect |
| --- | --- | --- |
| `GET /api/v1/models` | authenticated | read-only catalogue/status |
| `POST /api/v1/models/{id}/verify` | admin | re-hash local files |
| `DELETE /api/v1/models/{id}` | admin | remove local files |
| `POST /api/v1/models/{id}/load` | admin | run isolated probe (fails closed without a configured runner) |
| `POST /api/v1/models/{id}/unload` | admin | report stateless unload |
| `GET /api/v1/languages` | authenticated | language catalogue, route, fallback reason |
| `GET /api/v1/health/tts` | public | honest `available=false` TTS status |

There is deliberately no `POST /api/v1/models/{id}/install`.

## Dependency isolation

Evaluation dependencies live in `.venv-nlp`, separate from the FastAPI backend
venv. Only the exact reviewed versions in the catalogue's `dependency_spec`
are installed. The backend never imports PyTorch or Transformers.
