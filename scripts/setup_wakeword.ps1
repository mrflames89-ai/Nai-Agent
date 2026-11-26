<#
Creates an isolated Python 3.11 environment for Phase 6 wake-word evaluation.

This script installs only runtime packages. It does NOT download a wake-word
model, open a microphone, evaluate audio, or claim activation. The backend
virtual environment is intentionally untouched.
#>
param(
    [string]$PythonPath = "$env:LOCALAPPDATA\Programs\Python\Python311\python.exe",
    [switch]$InstallPython,
    [switch]$Reinstall
)

$ErrorActionPreference = 'Stop'

$repo = Split-Path -Parent $PSScriptRoot
$venv = Join-Path $repo '.venv-wakeword'
$pythonTargetDir = "$env:LOCALAPPDATA\Programs\Python\Python311"
$installerUrl = 'https://www.python.org/ftp/python/3.11.9/python-3.11.9-amd64.exe'
$installerHash = '5EE42C4EEE1E6B4464BB23722F90B45303F79442DF63083F05322F1785F5FDDE'

if (-not (Test-Path -LiteralPath $PythonPath)) {
    if (-not $InstallPython) {
        throw "Python 3.11 not found at '$PythonPath'. Install it, pass -PythonPath, or rerun with -InstallPython."
    }
    $installer = Join-Path $env:TEMP 'python-3.11.9-amd64.exe'
    if (-not (Test-Path -LiteralPath $installer)) {
        Write-Host "Downloading signed Python 3.11.9 installer from python.org..."
        Invoke-WebRequest -Uri $installerUrl -OutFile $installer
    }
    $actualHash = (Get-FileHash -Algorithm SHA256 -LiteralPath $installer).Hash
    if ($actualHash -ne $installerHash) {
        throw "Python installer SHA-256 mismatch: $actualHash"
    }
    Write-Host 'Installer hash verified; installing to user-local directory without changing PATH...'
    $process = Start-Process -FilePath $installer -ArgumentList @(
        '/quiet',
        'InstallAllUsers=0',
        'PrependPath=0',
        'Include_test=0',
        'Include_launcher=0',
        "TargetDir=$pythonTargetDir"
    ) -Wait -PassThru
    if ($process.ExitCode -ne 0) {
        throw "Python installer failed with exit code $($process.ExitCode)"
    }
}

$version = & $PythonPath -c "import sys; print(f'{sys.version_info[0]}.{sys.version_info[1]}.{sys.version_info[2]}')"
if ($version -ne '3.11.9') {
    throw "Expected Python 3.11.9, found $version at '$PythonPath'"
}

if (-not (Test-Path -LiteralPath $venv) -or $Reinstall) {
    Write-Host "Creating isolated environment at $venv..."
    & $PythonPath -m venv $venv
}

$venvPython = Join-Path $venv 'Scripts\python.exe'
& $venvPython -m pip install --upgrade --no-cache-dir 'pip==26.3'
& $venvPython -m pip install --no-cache-dir 'numpy==1.26.4' 'onnxruntime==1.32.0' 'openwakeword==0.6.0'

Write-Host ''
Write-Host 'Isolated wake-word runtime versions:'
& $venvPython -c "import importlib.metadata as m; print('python=' + __import__('sys').version.split()[0]); print('onnxruntime=' + m.version('onnxruntime')); print('openwakeword=' + m.version('openwakeword')); print('numpy=' + m.version('numpy'))"
Write-Host ''
Write-Host 'No model was downloaded and no wake-word activation was tested.'
Write-Host "Next: python scripts/check_wake_word_readiness.py --python \"$venvPython\""
