$ErrorActionPreference = 'Stop'
$RepoRoot = Split-Path -Parent $PSScriptRoot
$VenvPython = Join-Path $RepoRoot '.venv\Scripts\python.exe'

if (-not (Test-Path $VenvPython)) {
    throw 'Project .venv is missing. Run .\scripts\setup_windows.ps1 first.'
}

Push-Location $RepoRoot
try {
    & $VenvPython -c "import sys; print('LEADLIFT Python:', sys.version); raise SystemExit(0 if sys.implementation.name == 'cpython' and sys.version_info >= (3, 11, 5) and sys.version_info[:2] == (3, 11) else 1)"
    if ($LASTEXITCODE -ne 0) {
        throw 'Unsupported project interpreter. Run setup_windows.ps1 after installing CPython 3.11.5+.'
    }

    Write-Host 'Starting LEADLIFT. The launcher runs preflight and binds to 127.0.0.1:8501.'
    Write-Host 'Stop the application with Ctrl+C in this window.'
    & $VenvPython (Join-Path $RepoRoot 'run.py')
    if ($LASTEXITCODE -ne 0) {
        throw 'LEADLIFT stopped before or during startup. Review the preflight message; do not bypass the keyring or SQLCipher checks.'
    }
}
finally {
    Pop-Location
}
