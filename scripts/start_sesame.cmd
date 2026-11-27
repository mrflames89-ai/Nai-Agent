@echo off
REM One-command launcher for the loopback Sesame service; no policy change needed.
setlocal
set "SCRIPT=%~dp0start_sesame.ps1"
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%SCRIPT%" %*
endlocal
