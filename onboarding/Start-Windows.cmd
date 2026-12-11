@echo off
setlocal
cd /d "%~dp0"
powershell.exe -NoLogo -NoProfile -File "%~dp0setup-windows.ps1" %*
set "TSP_RESULT=%ERRORLEVEL%"
if not "%TSP_RESULT%"=="0" echo If company policy blocks scripts or installation, ask IT. This kit does not change execution policy.
pause
exit /b %TSP_RESULT%
