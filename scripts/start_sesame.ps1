<#
.SYNOPSIS
Starts the loopback-only Sesame CSM service from the isolated venv.

.DESCRIPTION
The service refuses generation unless reports/sesame_evaluation.json contains
real local audio evidence from the pinned checkout. Logs and PID files are
written to the git-ignored logs/ directory. Run scripts/setup_sesame.ps1 and
scripts/evaluate_sesame.py on a CUDA host before expecting generation to work.

Usage:
    .\scripts\start_sesame.cmd
    .\scripts\start_sesame.cmd -Status
    .\scripts\start_sesame.cmd -Stop
#>
[CmdletBinding(DefaultParameterSetName = 'Start')]
param(
    [Parameter(ParameterSetName = 'Start')][switch]$Status,
    [Parameter(ParameterSetName = 'Stop')][switch]$Stop,
    [string]$BindHost = '127.0.0.1',
    [int]$Port = 9010
)

$ErrorActionPreference = 'Stop'
if ($BindHost -notin @('127.0.0.1', 'localhost', '::1')) {
    throw 'Sesame service must bind to a loopback interface only.'
}
$root = Split-Path -Parent $PSScriptRoot
$logDir = Join-Path $root 'logs'
$pidFile = Join-Path $logDir 'nai-sesame.pid'
$healthUrl = "http://127.0.0.1:$Port/health"
$runtimeDir = Join-Path $root 'nai-runtime'
$venvPython = Join-Path $root '.venv-sesame\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $venvPython)) { $venvPython = Join-Path $root '.venv-sesame\bin\python' }

function Test-Listening([int]$Value) {
    return [bool](Get-NetTCPConnection -LocalPort $Value -State Listen -ErrorAction SilentlyContinue)
}

function Read-Pid([string]$Path) {
    if (-not (Test-Path -LiteralPath $Path)) { return $null }
    $value = (Get-Content -LiteralPath $Path -Raw).Trim()
    if ($value -match '^\d+$') { return [int]$value }
    return $null
}

function Show-Health {
    if (-not (Test-Path -LiteralPath $logDir)) { New-Item -ItemType Directory -Path $logDir | Out-Null }
    try {
        $response = Invoke-WebRequest -Uri $healthUrl -TimeoutSec 10 -UseBasicParsing
        Write-Host "Health: HTTP $($response.StatusCode) $($response.Content)"
    } catch {
        Write-Host "Health: unavailable ($($_.Exception.Message))"
    }
    Write-Host "Endpoint: http://127.0.0.1:$Port/synthesize (loopback only)"
}

if ($Stop) {
    $saved = Read-Pid $pidFile
    if ($saved -and (Get-Process -Id $saved -ErrorAction SilentlyContinue)) {
        Stop-Process -Id $saved -Force
        Write-Host "stopped sesame service (PID $saved)"
    } else {
        Write-Host 'sesame service was not running from this script'
    }
    Remove-Item -LiteralPath $pidFile -ErrorAction SilentlyContinue
    return
}

if (-not (Test-Path -LiteralPath $venvPython)) {
    throw "Sesame venv not found at $venvPython. Run scripts/setup_sesame.ps1 first."
}
if (-not (Test-Path -LiteralPath $logDir)) { New-Item -ItemType Directory -Path $logDir | Out-Null }

if ($Status) {
    Write-Host "listening: $(Test-Listening $Port)"
    Show-Health
    return
}

if (Test-Listening $Port) {
    Write-Host 'sesame service already listening; not starting a second instance'
} else {
    $process = Start-Process -FilePath $venvPython -ArgumentList @(
        '-m', 'text_to_speech.sesame.service', '--host', $BindHost, '--port', "$Port"
    ) -WorkingDirectory $runtimeDir -WindowStyle Hidden `
        -RedirectStandardOutput (Join-Path $logDir 'nai-sesame.out.log') `
        -RedirectStandardError (Join-Path $logDir 'nai-sesame.err.log') -PassThru
    Set-Content -LiteralPath $pidFile -Value $process.Id -Encoding ascii
    Write-Host "started sesame service (PID $($process.Id))"
}

$deadline = (Get-Date).AddSeconds(30)
while ((Get-Date) -lt $deadline -and -not (Test-Listening $Port)) {
    Start-Sleep -Seconds 1
}
Show-Health
