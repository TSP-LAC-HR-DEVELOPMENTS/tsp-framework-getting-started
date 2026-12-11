[CmdletBinding()]
param(
    [ValidateSet('Menu', 'Setup', 'Check', 'Project')]
    [string]$Mode = 'Menu'
)
$ErrorActionPreference = 'Stop'

function Refresh-ToolPath {
    $extra = @(
        "$env:LOCALAPPDATA\Programs\Microsoft VS Code\bin",
        "$env:ProgramFiles\Microsoft VS Code\bin",
        "$env:ProgramFiles\Git\cmd",
        "$env:LOCALAPPDATA\Programs\Git\cmd",
        "$env:ProgramFiles\GitHub CLI"
    )
    foreach ($key in @('HKCU:\Software\Microsoft\Windows\CurrentVersion\App Paths\Code.exe',
                       'HKLM:\Software\Microsoft\Windows\CurrentVersion\App Paths\Code.exe')) {
        $entry = Get-Item -LiteralPath $key -ErrorAction SilentlyContinue
        if ($entry) {
            $native = [Environment]::ExpandEnvironmentVariables(([string]$entry.GetValue('')).Trim('"'))
            if ($native) { $extra += Join-Path (Split-Path $native -Parent) 'bin' }
        }
    }
    foreach ($native in @(Get-Process -Name Code -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Path -Unique)) {
        if ($native) { $extra += Join-Path (Split-Path $native -Parent) 'bin' }
    }
    $paths = ($extra + @([Environment]::GetEnvironmentVariable('Path', 'User'),
                        [Environment]::GetEnvironmentVariable('Path', 'Machine'), $env:Path)) -join ';'
    $env:Path = (($paths -split ';') | Where-Object { $_ } | Select-Object -Unique) -join ';'
}

function Find-Python {
    $candidates = @(
        @{ Program = 'py'; Args = @('-3.13') },
        @{ Program = 'py'; Args = @('-3') },
        @{ Program = "$env:LOCALAPPDATA\Programs\Python\Python313\python.exe"; Args = @() },
        @{ Program = "$env:ProgramFiles\Python313\python.exe"; Args = @() },
        @{ Program = 'python'; Args = @() }
    )
    foreach ($candidate in $candidates) {
        $command = Get-Command $candidate.Program -ErrorAction SilentlyContinue
        if (-not $command) { continue }
        # Do not trigger the Windows Store's Python execution alias.
        if ($command.Source -like '*\Microsoft\WindowsApps\python.exe') { continue }
        $pythonArgs = $candidate.Args + @('-c', 'import sys; print(sys.executable) if sys.version_info >= (3,11) else sys.exit(1)')
        $previous = $ErrorActionPreference
        $ErrorActionPreference = 'Continue'
        $found = & $command.Source @pythonArgs 2>$null
        $pythonStatus = $LASTEXITCODE
        $ErrorActionPreference = $previous
        if ($pythonStatus -eq 0 -and $found) { return [string]($found | Select-Object -Last 1) }
    }
    return $null
}

function Install-Tool([string]$Id) {
    Write-Host "Installing $Id from the WinGet community source. Review any installer prompts."
    & winget install --id $Id --exact --source winget
    if ($LASTEXITCODE -ne 0) { throw "Installation of $Id did not complete. Ask IT about permissions/proxy restrictions, then rerun setup." }
    Refresh-ToolPath
}

$interactiveMenu = $Mode -eq 'Menu'
while ($true) {
  try {
    if ($interactiveMenu) {
        Write-Host "TSP Framework setup kit 0.1.2`n1. Set up my computer`n2. Check my setup`n3. Create/open my project`n4. Exit"
        $choice = Read-Host 'Choose 1-4'
        $Mode = switch ($choice) { '1' { 'Setup' } '2' { 'Check' } '3' { 'Project' } '4' { exit 0 } default { throw 'Choose a listed option.' } }
    }
    Refresh-ToolPath
    $python = Find-Python
    if ($Mode -eq 'Setup') {
        Write-Host 'Setup keeps existing installations. It installs missing Git, GitHub CLI, Python and VS Code, then offers extensions and sign-in.'
        if ((Read-Host 'Continue? Type YES') -cne 'YES') {
            if ($interactiveMenu) { continue }
            exit 0
        }
        $missing = @()
        foreach ($tool in @(@{ Command='git'; Id='Git.Git' },
                             @{ Command='gh'; Id='GitHub.cli' },
                             @{ Command='code'; Id='Microsoft.VisualStudioCode' })) {
            if (-not (Get-Command $tool.Command -ErrorAction SilentlyContinue)) { $missing += $tool.Id }
        }
        if (-not $python) { $missing += 'Python.Python.3.13' }
        if ($missing.Count -gt 0 -and -not (Get-Command winget -ErrorAction SilentlyContinue)) {
            throw 'WinGet is unavailable. Ask IT to install App Installer or the four tools from the manual guide. https://aka.ms/getwinget'
        }
        foreach ($package in $missing) { Install-Tool $package }
        $python = Find-Python
    }
    if (-not $python) { throw 'Python 3.11+ was not found. Choose Set up my computer, or ask IT to install Python, then reopen the kit.' }
    $action = $Mode.ToLowerInvariant()
    & $python (Join-Path $PSScriptRoot 'onboarding.py') $action
    $tspResult = $LASTEXITCODE
  } catch {
    Write-Host "Action needed: $($_.Exception.Message)" -ForegroundColor Yellow
    $tspResult = 1
  }
  if (-not $interactiveMenu) { exit $tspResult }
  if ($tspResult -ne 0) { Write-Host 'The action stopped. You can fix the reported issue and retry from this menu, or choose 4 to exit.' -ForegroundColor Yellow }
  Write-Host ''
}
