# Bandit on the application code, pip-audit on what the Windows build distributes (Qt for Python and the
# PyInstaller bootloader), then on the whole development environment.
param([string]$Python = "")

$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
if (-not $Python) { $Python = Join-Path $projectRoot '.venv\Scripts\python.exe' }
$distributed = Join-Path $env:TEMP "coralpick-distributed-$PID.txt"
Push-Location $projectRoot
try {
    & $Python -m pip check
    if ($LASTEXITCODE -ne 0) { throw 'Dependency consistency check failed.' }
    & $Python -m bandit -r src -q
    if ($LASTEXITCODE -ne 0) { throw 'Security analysis failed.' }
    & $Python -m pip freeze --exclude-editable | Select-String -Pattern '^(PySide6|shiboken6|pyinstaller)' | Set-Content $distributed
    Get-Content $distributed | Write-Host
    & $Python -m pip_audit -r $distributed --progress-spinner off
    if ($LASTEXITCODE -ne 0) { throw 'Vulnerability audit of the distributed dependencies failed or unavailable.' }
    & $Python -m pip_audit --skip-editable --progress-spinner off
    if ($LASTEXITCODE -ne 0) { throw 'Vulnerability audit of the environment failed or unavailable.' }
} finally {
    Remove-Item $distributed -ErrorAction SilentlyContinue
    Pop-Location
}
