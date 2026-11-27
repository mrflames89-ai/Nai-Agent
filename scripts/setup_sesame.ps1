<#
.SYNOPSIS
SESAME-02: prepare an isolated, CUDA-capable Sesame CSM runtime on this host.

.DESCRIPTION
Creates .venv-sesame with Python 3.10, installs the pinned upstream requirements
with CUDA torch wheels, verifies the pinned third_party/csm checkout, and checks
that torch sees a CUDA GPU. It does NOT download model weights, run generation,
or modify the backend. Generation stays blocked until SESAME-03 evidence is
produced by scripts/evaluate_sesame.py on this machine.

Usage:
    .\scripts\setup_sesame.ps1
    .\scripts\setup_sesame.ps1 -PythonExe C:\Path\To\python310.exe
#>
[CmdletBinding()]
param(
    [string]$PythonExe = "",
    [string]$TorchIndexUrl = "",
    [switch]$Force
)

$ErrorActionPreference = "Stop"
if ([string]::IsNullOrWhiteSpace($TorchIndexUrl)) {
    if ($env:NAI_TORCH_CUDA_INDEX) { $TorchIndexUrl = $env:NAI_TORCH_CUDA_INDEX }
    else { $TorchIndexUrl = "https://download.pytorch.org/whl/cu121" }
}
$root = Split-Path -Parent $PSScriptRoot
$venv = Join-Path $root ".venv-sesame"
$csm = Join-Path $root "third_party\csm"
$pinnedCommit = "daed31e6d42cf71873999075de204fa37d2acec3"

function Find-Python310 {
    param([string]$Explicit)
    if (-not [string]::IsNullOrWhiteSpace($Explicit)) {
        if (-not (Test-Path -LiteralPath $Explicit)) { throw "Python not found: $Explicit" }
        return $Explicit
    }
    foreach ($candidate in @(@('py', '-3.10'), @('python3.10'), @('python'))) {
        $launchArgs = @($candidate | Select-Object -Skip 1) + @('-c', 'import sys; print(sys.executable)')
        try {
            $output = & $candidate[0] @launchArgs 2>$null
            if ($LASTEXITCODE -eq 0 -and $output) { return ($output | Select-Object -First 1) }
        } catch { continue }
    }
    foreach ($path in @(
        (Join-Path $env:LOCALAPPDATA 'Programs\Python\Python310\python.exe'),
        'C:\Python310\python.exe',
        '/usr/bin/python3.10'
    )) {
        if ($path -and (Test-Path -LiteralPath $path)) { return $path }
    }
    throw "Python 3.10 was not found. Install the signed Python 3.10 installer, then re-run with -PythonExe <path>."
}

$sourcePython = Find-Python310 $PythonExe
$version = & $sourcePython -c "import sys; print(f'{sys.version_info.major}.{sys.version_info.minor}')"
if ($version -ne '3.10') {
    throw "Sesame CSM is pinned to Python 3.10; found $version at $sourcePython."
}
Write-Host "Using Python $version at $sourcePython"

if (-not (Test-Path -LiteralPath (Join-Path $csm '.git'))) {
    Write-Host "Cloning pinned Sesame CSM checkout..."
    git clone https://github.com/SesameAILabs/csm.git $csm
}
$actualCommit = (git -C $csm rev-parse HEAD).Trim()
if ($actualCommit -ne $pinnedCommit) {
    if (-not $Force) {
        throw "CSM checkout is $actualCommit, expected $pinnedCommit. Re-run with -Force to check out the pinned commit."
    }
    git -C $csm checkout $pinnedCommit
    Write-Host "Checked out pinned commit $pinnedCommit"
} else {
    Write-Host "CSM checkout is pinned at $actualCommit"
}

if (-not (Test-Path -LiteralPath $venv) -or $Force) {
    Write-Host "Creating isolated environment at $venv"
    & $sourcePython -m venv $venv
}
$sesamePython = Join-Path $venv 'Scripts\python.exe'
if (-not (Test-Path -LiteralPath $sesamePython)) { $sesamePython = Join-Path $venv 'bin\python' }
if (-not (Test-Path -LiteralPath $sesamePython)) { throw "Sesame venv python not found at $venv" }

Write-Host "Upgrading pip in the isolated environment..."
& $sesamePython -m pip install --upgrade pip
Write-Host "Installing CUDA torch wheels from $TorchIndexUrl..."
& $sesamePython -m pip install "torch==2.4.0" "torchaudio==2.4.0" --index-url $TorchIndexUrl
Write-Host "Installing pinned CSM dependencies..."
& $sesamePython -m pip install tokenizers==0.21.0 transformers==4.49.0 huggingface_hub==0.28.1 moshi==0.2.2 torchtune==0.4.0 torchao==0.9.0
Write-Host "Installing silentcipher..."
& $sesamePython -m pip install "silentcipher @ git+https://github.com/SesameAILabs/silentcipher@master"

if ($env:OS -eq 'Windows_NT') {
    try {
        $triton = & $sesamePython -m pip show triton 2>$null
        if ($triton) {
            Write-Host "Replacing triton with triton-windows on Windows..."
            & $sesamePython -m pip uninstall -y triton
            & $sesamePython -m pip install triton-windows
        }
    } catch {
        Write-Host "Warning: triton-windows substitution failed; continue only if the evaluator succeeds."
    }
}

$cuda = & $sesamePython -c "import torch; assert torch.cuda.is_available(), 'torch reports no CUDA device'; print(torch.cuda.get_device_name(0))"
Write-Host "CUDA device: $cuda"

if (-not (Get-Command ffmpeg -ErrorAction SilentlyContinue)) {
    Write-Host "Warning: ffmpeg is not on PATH; WAV-only generation does not require it."
}

Write-Host ''
Write-Host 'SESAME-02 environment ready. Next steps (generation remains gated):'
Write-Host '1. Set HF_TOKEN (or huggingface-cli login) for sesame/csm-1b access.'
Write-Host '2. .\.venv-sesame\Scripts\python.exe scripts/evaluate_sesame.py'
Write-Host '3. .\scripts\start_sesame.cmd   (starts the loopback Sesame service)'
Write-Host '4. Start NAI with NAI_TTS_PROVIDER=sesame only after step 2 writes real evidence.'
