# Windows entry point: makes sure Python is installed, then runs install.py with the same options.
#   powershell -ExecutionPolicy Bypass -File install.ps1 [--check] [--dry-run] [--extras] [--whisper] [--accept-agreements]
$ErrorActionPreference = "Stop"

function Update-SessionPath {
    $machine = [Environment]::GetEnvironmentVariable("Path", "Machine")
    $user = [Environment]::GetEnvironmentVariable("Path", "User")
    $env:Path = "$machine;$user;$env:LOCALAPPDATA\Microsoft\WinGet\Links"
}

# Use the py launcher: a bare "python" can be the Microsoft Store stub that only opens the Store.
if (-not (Get-Command py -ErrorAction SilentlyContinue)) {
    if (-not (Get-Command winget -ErrorAction SilentlyContinue)) {
        Write-Error "Python and winget are both missing. Install 'App Installer' from the Microsoft Store (gives winget), or Python 3.12 from python.org, then run this again."
    }
    Write-Host "Installing Python 3.12 with winget..."
    $extra = @()
    if ($args -contains "--accept-agreements") { $extra = @("--accept-source-agreements", "--accept-package-agreements") }
    winget install --id Python.Python.3.12 -e @extra
    Update-SessionPath
    if (-not (Get-Command py -ErrorAction SilentlyContinue)) {
        Write-Error "Python did not install (winget may need agreements: re-run with --accept-agreements), or open a new PowerShell window and run this again."
    }
}

& py -3 "$PSScriptRoot\install.py" @args
exit $LASTEXITCODE
