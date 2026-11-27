@echo off
REM One-command local launcher. Does not change the system execution policy.
setlocal
set "SCRIPT=%~dp0start_local.ps1"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%SCRIPT%" %*
endlocal
