# SESAME-02 preparation script. Does NOT claim Sesame is working.
# Run after you have an isolated Python 3.10 environment and the right hardware.
$ErrorActionPreference = "Stop"

$repo = "third_party/csm"
if (-not (Test-Path $repo)) {
  git clone https://github.com/SesameAILabs/csm.git $repo
}

Write-Host "Pinned Sesame repo at $(git -C $repo rev-parse HEAD)"
Write-Host "Create a separate Python 3.10 venv, then install requirements."
Write-Host "Windows note: replace triton with triton-windows if the upstream install fails."
Write-Host "Set NO_TORCH_COMPILE=1 before running the official example."
Write-Host "Do not mark SESAME-02/03 complete until python run_csm.py succeeds and is recorded in TEST_REPORT.md."
