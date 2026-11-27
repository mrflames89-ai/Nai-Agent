<#
.SYNOPSIS
Local deployment helper for NAI: starts the backend and web client with the
real local providers and reports their health.

.DESCRIPTION
Starts only services that are not already listening, so it is safe to re-run.
The backend uses NAI_AI_PROVIDER=ollama and NAI_STT_PROVIDER=whisper_cpp; the
mock providers are never enabled by this script. Logs and PID files are written
to the git-ignored logs/ directory. Nothing is sent to an external service.

Usage:
    .\scripts\start_local.ps1            # start missing services, then show status
    .\scripts\start_local.ps1 -Status    # show status only
    .\scripts\start_local.ps1 -Stop      # stop services started by this script
#>
[CmdletBinding(DefaultParameterSetName = 'Start')]
param(
    [Parameter(ParameterSetName = 'Start')][switch]$Status,
    [Parameter(ParameterSetName = 'Stop')][switch]$Stop,
    [int]$BackendPort = 8000,
    [int]$FrontendPort = 3000,
    [int]$StartupTimeoutSeconds = 90
)

$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$logDir = Join-Path $root 'logs'
$backendPidFile = Join-Path $logDir 'nai-backend.pid'
$frontendPidFile = Join-Path $logDir 'nai-frontend.pid'
$backendHealth = "http://127.0.0.1:$BackendPort/api/v1/health"
$frontendStatus = "http://127.0.0.1:$FrontendPort/status"

function Test-Listening([int]$Port) {
    return [bool](Get-NetTCPConnection -LocalPort $Port -State Listen -ErrorAction SilentlyContinue)
}

function Invoke-Json([string]$Uri) {
    try {
        $response = Invoke-WebRequest -Uri $Uri -TimeoutSec 10 -UseBasicParsing
        if ($response.StatusCode -ne 200) { return "HTTP $($response.StatusCode)" }
        return ($response.Content -replace '\s+', ' ').Trim()
    } catch {
        return "unavailable: $($_.Exception.Message)"
    }
}

function Save-Pid([string]$Path, [int]$Id) {
    Set-Content -LiteralPath $Path -Value $Id -Encoding ascii
}

function Read-Pid([string]$Path) {
    if (-not (Test-Path -LiteralPath $Path)) { return $null }
    $value = (Get-Content -LiteralPath $Path -Raw).Trim()
    if ($value -match '^\d+$') { return [int]$value }
    return $null
}

function Stop-ProcessTree([int]$RootId) {
    # uvicorn and Next.js each spawn a worker that owns the listening socket.
    # Stop the launcher and all descendants so a later Start is not blocked.
    $all = @(Get-CimInstance Win32_Process)
    $ids = [System.Collections.Generic.List[int]]::new()
    $ids.Add($RootId)
    $frontier = @($RootId)
    while ($frontier.Count -gt 0) {
        $next = @()
        foreach ($process in $all) {
            if ($frontier -contains $process.ParentProcessId -and -not $ids.Contains([int]$process.ProcessId)) {
                $ids.Add([int]$process.ProcessId)
                $next += [int]$process.ProcessId
            }
        }
        $frontier = $next
    }
    foreach ($id in $ids) {
        Stop-Process -Id $id -Force -ErrorAction SilentlyContinue
    }
    "stopped $($ids.Count) process(es) rooted at PID $RootId"
}

function Get-HealthSummary {
    Write-Host ''
    Write-Host "Backend:  $backendHealth"
    Write-Host "  $(Invoke-Json $backendHealth)"
    Write-Host "  STT:      $(Invoke-Json "http://127.0.0.1:$BackendPort/api/v1/health/stt")"
    Write-Host "  Wake:     $(Invoke-Json "http://127.0.0.1:$BackendPort/api/v1/health/wake-word")"
    Write-Host "Frontend: $frontendStatus (HTTP $(try { (Invoke-WebRequest -Uri $frontendStatus -TimeoutSec 10 -UseBasicParsing).StatusCode } catch { 'unavailable' }))"
    Write-Host "Ollama:   $(Invoke-Json 'http://127.0.0.1:11434/api/tags')"
    Write-Host ''
    Write-Host "Open the app at $frontendStatus"
    Write-Host 'Register a new account in the UI; no credentials are stored by this script.'
}

if ($Stop) {
    foreach ($pair in @(@($backendPidFile, 'backend'), @($frontendPidFile, 'frontend'))) {
        $pidFile = $pair[0]
        $label = $pair[1]
        $saved = Read-Pid $pidFile
        if ($saved -and (Get-Process -Id $saved -ErrorAction SilentlyContinue)) {
            Write-Host "${label}: $(Stop-ProcessTree $saved)"
        } else {
            Write-Host "$label was not running from this script"
        }
        Remove-Item -LiteralPath $pidFile -ErrorAction SilentlyContinue
    }
    return
}

if (-not (Test-Path -LiteralPath $logDir)) {
    New-Item -ItemType Directory -Path $logDir | Out-Null
}

if ($Status) {
    Write-Host "backend listening:  $(Test-Listening $BackendPort)"
    Write-Host "frontend listening: $(Test-Listening $FrontendPort)"
    Get-HealthSummary
    return
}

$backendPython = Join-Path $root '.venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $backendPython)) {
    throw "Backend venv not found at $backendPython. Run: python -m venv .venv; .\\.venv\\Scripts\\python.exe -m pip install -r backend/requirements.txt"
}
$node = (Get-Command node.exe -ErrorAction SilentlyContinue).Source
if (-not $node) { throw 'node.exe not found on PATH.' }
$nextBin = Join-Path $root 'frontend\node_modules\next\dist\bin\next'
if (-not (Test-Path -LiteralPath $nextBin)) {
    throw "Frontend dependencies missing at $nextBin. Run 'npm.cmd install' in frontend/."
}

try {
    $null = Invoke-WebRequest -Uri 'http://127.0.0.1:11434/api/tags' -TimeoutSec 5 -UseBasicParsing
    Write-Host 'Ollama loopback: OK'
} catch {
    Write-Host 'Ollama loopback: NOT AVAILABLE - text chat will fail until Ollama is running.'
}

if (-not (Test-Listening $BackendPort)) {
    $env:NAI_AI_PROVIDER = 'ollama'
    $env:NAI_STT_PROVIDER = 'whisper_cpp'
    $process = Start-Process -FilePath $backendPython -ArgumentList @(
        '-m', 'uvicorn', 'backend.app.main:app',
        '--host', '127.0.0.1', '--port', "$BackendPort"
    ) -WorkingDirectory $root -WindowStyle Hidden `
        -RedirectStandardOutput (Join-Path $logDir 'nai-backend.out.log') `
        -RedirectStandardError (Join-Path $logDir 'nai-backend.err.log') -PassThru
    Save-Pid $backendPidFile $process.Id
    Write-Host "started backend (PID $($process.Id))"
} else {
    Write-Host 'backend already listening; not starting a second instance'
}

if (-not (Test-Listening $FrontendPort)) {
    $process = Start-Process -FilePath $node -ArgumentList @(
        'node_modules\next\dist\bin\next', 'dev',
        '-H', '127.0.0.1', '-p', "$FrontendPort"
    ) -WorkingDirectory (Join-Path $root 'frontend') -WindowStyle Hidden `
        -RedirectStandardOutput (Join-Path $logDir 'nai-frontend.out.log') `
        -RedirectStandardError (Join-Path $logDir 'nai-frontend.err.log') -PassThru
    Save-Pid $frontendPidFile $process.Id
    Write-Host "started frontend (PID $($process.Id))"
} else {
    Write-Host 'frontend already listening; not starting a second instance'
}

$deadline = (Get-Date).AddSeconds($StartupTimeoutSeconds)
while ((Get-Date) -lt $deadline) {
    $backendUp = Test-Listening $BackendPort
    $frontendUp = Test-Listening $FrontendPort
    if ($backendUp -and $frontendUp) { break }
    Start-Sleep -Seconds 1
}

$stt = Invoke-Json "http://127.0.0.1:$BackendPort/api/v1/health/stt"
if ($stt -match '"available":false' -or $stt -match 'unavailable') {
    Write-Host ''
    Write-Host 'Note: speech recognition reports unavailable. On this host Smart App Control'
    Write-Host 'blocks the unsigned whisper.cpp ggml-base.dll; text chat and all other'
    Write-Host 'completed phases still work. No STT capability is claimed in that state.'
}

Get-HealthSummary
