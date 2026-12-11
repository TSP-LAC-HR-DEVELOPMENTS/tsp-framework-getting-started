$errorsFound = $null
$tokens = $null
$path = Join-Path $PSScriptRoot '../onboarding/setup-windows.ps1'
$null = [System.Management.Automation.Language.Parser]::ParseFile($path, [ref]$tokens, [ref]$errorsFound)
if ($errorsFound.Count -gt 0) {
    $errorsFound | ForEach-Object { Write-Error $_.Message }
    exit 1
}
Write-Host 'PowerShell syntax passed.'
