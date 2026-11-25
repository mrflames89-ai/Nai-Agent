<#
.SYNOPSIS
Installs the verified whisper.cpp Windows CPU runtime and English models.

.DESCRIPTION
Downloads release b5907 of ggml-org/whisper.cpp and the ggml-base.en /
ggml-small.en models from the official Hugging Face repository. Every download
is verified against a published SHA-256 digest before it is accepted. Runtime
binaries and model weights are written under third_party/whispercpp/ and are
git-ignored; no model weights are committed.
#>

[CmdletBinding()]
param(
    [string[]]$Models = @("base.en", "small.en"),
    [string]$ReleaseTag = "b5907",
    [string]$InstallRoot = ""
)

$ErrorActionPreference = "Stop"
if ([string]::IsNullOrWhiteSpace($InstallRoot)) {
    $scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
    $InstallRoot = Join-Path (Split-Path -Parent $scriptDir) "third_party\whispercpp"
}
$zipName = "whisper-bin-x64.zip"
$zipUrl = "https://github.com/ggml-org/whisper.cpp/releases/download/$ReleaseTag/$zipName"
$zipSha256 = "ecca07b277d943e9b9f4712856a144b857271a6b333104e511e1988e80db582b"

$modelInfo = @{
    "base.en"  = @{
        file = "ggml-base.en.bin"
        sha  = "a03779c86df3323075f5e796cb2ce5029f00ec8869eee3fdfb897afe36c6d002"
    }
    "small.en" = @{
        file = "ggml-small.en.bin"
        sha  = "c6138d6d58ecc8322097e0f987c32f1be8bb0a18532a3f88f734d1bbf9c41e5d"
    }
}

function Assert-Sha256 {
    param([string]$Path, [string]$Expected)
    $actual = (Get-FileHash -Algorithm SHA256 -Path $Path).Hash.ToLowerInvariant()
    if ($actual -ne $Expected.ToLowerInvariant()) {
        throw "SHA-256 mismatch for $Path. Expected $Expected, got $actual."
    }
    Write-Host "verified $Path"
}

$binDir = Join-Path $InstallRoot "bin"
$modelDir = Join-Path $InstallRoot "models"
New-Item -ItemType Directory -Force -Path $binDir, $modelDir | Out-Null

$cli = Join-Path $binDir "whisper-cli.exe"
$needsRuntime = -not (Test-Path $cli)
if ($needsRuntime) {
    $tempRoot = Join-Path ([System.IO.Path]::GetTempPath()) ("nai-whisper-" + [guid]::NewGuid().ToString("N"))
    New-Item -ItemType Directory -Force -Path $tempRoot | Out-Null
    $zipPath = Join-Path $tempRoot $zipName
    Write-Host "downloading $zipUrl"
    & curl.exe -fL --retry 3 --connect-timeout 20 -o $zipPath $zipUrl
    if ($LASTEXITCODE -ne 0) { throw "whisper.cpp runtime download failed" }
    Assert-Sha256 -Path $zipPath -Expected $zipSha256

    Add-Type -AssemblyName System.IO.Compression.FileSystem
    $extract = Join-Path $tempRoot "extract"
    [System.IO.Compression.ZipFile]::ExtractToDirectory($zipPath, $extract)
    $releaseDir = Join-Path $extract "Release"
    if (-not (Test-Path $releaseDir)) { throw "Release directory missing from runtime archive" }
    Get-ChildItem -Path $releaseDir -File -Filter "*.dll" | Copy-Item -Destination $binDir -Force
    Copy-Item -Path (Join-Path $releaseDir "whisper-cli.exe") -Destination $binDir -Force
    Remove-Item -Recurse -Force $tempRoot
    Write-Host "installed whisper.cpp CLI at $cli"
} else {
    Write-Host "whisper.cpp CLI already present at $cli"
}

foreach ($name in $Models) {
    if (-not $modelInfo.ContainsKey($name)) { throw "Unknown model '$name'. Use base.en or small.en." }
    $info = $modelInfo[$name]
    $target = Join-Path $modelDir $info.file
    $valid = (Test-Path $target) -and ((Get-FileHash -Algorithm SHA256 -Path $target).Hash.ToLowerInvariant() -eq $info.sha)
    if ($valid) {
        Write-Host "model $name already verified at $target"
        continue
    }
    $url = "https://huggingface.co/ggerganov/whisper.cpp/resolve/main/$($info.file)?download=true"
    Write-Host "downloading $url"
    & curl.exe -fL --retry 3 --connect-timeout 20 -o $target $url
    if ($LASTEXITCODE -ne 0) { throw "model $name download failed" }
    Assert-Sha256 -Path $target -Expected $info.sha
}

& $cli --help | Select-Object -First 3
Write-Host "whisper.cpp setup complete"
