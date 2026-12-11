$ErrorActionPreference = 'Stop'
$archive = Join-Path $PSScriptRoot '../_site/downloads/tsp-framework-setup.zip'
if (-not (Test-Path -LiteralPath $archive)) { throw 'Build the site before running Windows policy regression tests.' }
foreach ($scope in @('MachinePolicy', 'UserPolicy')) {
    if ((Get-ExecutionPolicy -Scope $scope) -ne 'Undefined') { throw "Runner has managed $scope. Policy fixtures cannot override it." }
}
$fixture = Join-Path ([IO.Path]::GetTempPath()) ("TSP O'Brien & Team " + [Guid]::NewGuid().ToString('N'))
$previousPolicy = $env:PSExecutionPolicyPreference
$previousPause = $env:TSP_NO_PAUSE
New-Item -ItemType Directory -Path $fixture | Out-Null
try {
    Expand-Archive -LiteralPath $archive -DestinationPath $fixture
    $kit = Join-Path $fixture 'tsp-framework-setup'
    $launcher = Join-Path $kit 'Start-Windows.cmd'
    $script = Join-Path $kit 'setup-windows.ps1'
    if ((Get-AuthenticodeSignature -LiteralPath $script).Status -ne 'NotSigned') { throw 'Update fixture expectations: distribution signature changed.' }
    # Only this disposable script is executed; no installation, authentication or SAP access.
    Set-Content -LiteralPath $script -Value "Write-Output 'FIXTURE_EXECUTED'; exit 0" -Encoding ASCII
    $env:TSP_NO_PAUSE = '1'

    function Test-LauncherCase([string]$Policy, [int]$ExpectedCode, [bool]$Diagnostic, [bool]$ExpectExecution) {
        # Process-only environment, inherited by child PowerShell; restored in finally.
        $env:PSExecutionPolicyPreference = $Policy
        $arguments = @()
        if ($Diagnostic) { $arguments = @('--diagnose') }
        $output = (& $launcher @arguments 2>&1 | Out-String)
        $actual = $LASTEXITCODE
        if ($actual -ne $ExpectedCode) { throw "$Policy returned $actual, expected $ExpectedCode. Output: $output" }
        if ($output.Contains('FIXTURE_EXECUTED') -ne $ExpectExecution) { throw "$Policy executed an unexpected code path. Output: $output" }
        Write-Host "PASS: $Policy, diagnostic=$Diagnostic, exit=$actual, executed=$ExpectExecution"
    }

    Set-Content -LiteralPath $script -Stream Zone.Identifier -Value "[ZoneTransfer]`r`nZoneId=3" -Encoding ASCII
    $env:PSExecutionPolicyPreference = 'RemoteSigned'
    $previousErrorAction = $ErrorActionPreference
    $ErrorActionPreference = 'Continue'
    $legacyOutput = (& powershell.exe -NoLogo -NoProfile -File $script 2>&1 | Out-String)
    $legacyCode = $LASTEXITCODE
    $ErrorActionPreference = $previousErrorAction
    if ($legacyCode -eq 0 -or $legacyOutput.Contains('FIXTURE_EXECUTED')) { throw 'The downloaded unsigned-script failure was not reproduced.' }
    Write-Host 'PASS: reproduced the original RemoteSigned/Internet-marked unsigned-script failure.'
    Test-LauncherCase 'RemoteSigned' 22 $true $false
    Test-LauncherCase 'RemoteSigned' 22 $false $false

    # Scope the documented recovery to this known, disposable fixture only.
    Unblock-File -LiteralPath $script
    Test-LauncherCase 'RemoteSigned' 0 $true $false
    Test-LauncherCase 'RemoteSigned' 0 $false $true
    Test-LauncherCase 'AllSigned' 21 $false $false
    Test-LauncherCase 'Restricted' 20 $false $false

    Remove-Item -LiteralPath $script
    Test-LauncherCase 'RemoteSigned' 24 $true $false
    Write-Host 'Windows policy regression tests passed.'
} finally {
    $env:PSExecutionPolicyPreference = $previousPolicy
    $env:TSP_NO_PAUSE = $previousPause
    Remove-Item -LiteralPath $fixture -Recurse -Force
}
# Expected failing child processes must not become the test runner's exit status.
exit 0
