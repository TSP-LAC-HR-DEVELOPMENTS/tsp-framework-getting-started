@echo off
setlocal DisableDelayedExpansion
cd /d "%~dp0"
set "TSP_SETUP_SCRIPT=%~dp0setup-windows.ps1"
set "TSP_DIAGNOSE_ONLY=0"
if /i "%~1"=="--diagnose" set "TSP_DIAGNOSE_ONLY=1"
echo TSP Framework setup kit 0.1.2 - Windows policy check
powershell.exe -NoLogo -NoProfile -Command "$ErrorActionPreference='Stop'; if (-not (Test-Path -LiteralPath $env:TSP_SETUP_SCRIPT -PathType Leaf)) { exit 24 }; $policy=Get-ExecutionPolicy; $signature=(Get-AuthenticodeSignature -LiteralPath $env:TSP_SETUP_SCRIPT).Status.ToString(); $zone=Get-Content -LiteralPath $env:TSP_SETUP_SCRIPT -Stream Zone.Identifier -ErrorAction SilentlyContinue; $downloaded=[bool]($zone -match '^ZoneId=[34]$'); Write-Host ('Effective policy: '+$policy); Write-Host ('Script signature: '+$signature); Write-Host ('Internet download mark: '+$downloaded); if ($policy -eq 'Restricted') { exit 20 }; if ($policy -eq 'AllSigned' -and $signature -eq 'NotSigned') { exit 21 }; if ($policy -eq 'RemoteSigned' -and $downloaded -and $signature -eq 'NotSigned') { exit 22 }; if ($signature -ne 'Valid' -and $signature -ne 'NotSigned') { exit 23 }; exit 0"
set "TSP_RESULT=%ERRORLEVEL%"
if "%TSP_RESULT%"=="20" goto policy_restricted
if "%TSP_RESULT%"=="21" goto policy_all_signed
if "%TSP_RESULT%"=="22" goto policy_download
if "%TSP_RESULT%"=="23" goto policy_signature
if "%TSP_RESULT%"=="24" goto missing_files
if not "%TSP_RESULT%"=="0" goto policy_failed
if "%TSP_DIAGNOSE_ONLY%"=="1" goto policy_passed
powershell.exe -NoLogo -NoProfile -File "%TSP_SETUP_SCRIPT%" %*
set "TSP_RESULT=%ERRORLEVEL%"
if not "%TSP_RESULT%"=="0" echo Setup did not complete. Follow the action shown above.
goto finish

:policy_download
echo.
echo The downloaded setup-windows.ps1 is unsigned and RemoteSigned is blocking it.
echo Review the script from the official TSP download before trusting it.
echo If your IT policy permits this download, open the extracted kit folder:
echo Right-click setup-windows.ps1 - Properties - Unblock - Apply.
echo Then reopen Start-Windows.cmd.
echo Alternatively, in PowerShell opened in that folder, run:
echo   Unblock-File -LiteralPath .\setup-windows.ps1
echo This unblocks only that file. The launcher does not change execution policy.
goto finish

:policy_all_signed
echo.
echo AllSigned requires a trusted digital signature for this script.
echo This pilot kit is unsigned. Ask TSP/IT to review and sign the exact script
echo with an approved code-signing certificate, or provision the tools directly.
echo Unblocking the file does not satisfy AllSigned. No policy was changed.
goto finish

:policy_restricted
echo.
echo Restricted does not allow PowerShell script files to run.
echo Ask IT for an approved deployment method or approved script policy.
echo The launcher did not change the policy or run the installer.
goto finish

:policy_signature
echo.
echo The script has a signature that PowerShell could not validate.
echo Ask TSP/IT to check the exact download and signing certificate.
echo The launcher did not trust a certificate or run the installer.
goto finish

:missing_files
echo.
echo setup-windows.ps1 was not found. Extract all ZIP files into one folder first.
goto finish

:policy_failed
echo.
echo The read-only PowerShell policy check could not run. Show the error above to IT.
goto finish

:policy_passed
echo Policy checks permit starting this script. Diagnostic mode did not run it.

:finish
if not "%TSP_NO_PAUSE%"=="1" pause
exit /b %TSP_RESULT%
