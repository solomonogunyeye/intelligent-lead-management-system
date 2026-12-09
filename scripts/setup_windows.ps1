[CmdletBinding()]
param(
    [switch]$UseExistingVenv
)

$ErrorActionPreference = 'Stop'
$RepoRoot = Split-Path -Parent $PSScriptRoot
$VenvPath = Join-Path $RepoRoot '.venv'
$VenvPython = Join-Path $VenvPath 'Scripts\python.exe'
$PythonLauncher = Get-Command py -ErrorAction SilentlyContinue

if (-not $PythonLauncher) {
    throw 'The Python launcher (py.exe) was not found. Install 64-bit CPython 3.11.5 or newer in the 3.11 series from https://www.python.org/downloads/windows/, then rerun this script. No interpreter was downloaded or installed by this script.'
}

Push-Location $RepoRoot
try {
    & py -3.11 -c "import sys; print('Base interpreter:', sys.version); raise SystemExit(0 if sys.implementation.name == 'cpython' and sys.version_info >= (3, 11, 5) else 1)"
    if ($LASTEXITCODE -ne 0) {
        throw 'CPython 3.11.5 or newer is required. Install a complete 64-bit CPython 3.11 release from python.org; the project will not change global Python settings or install a runtime automatically.'
    }

    & py -3.11 -c "import ssl, zlib, sqlite3; print('OpenSSL:', ssl.OPENSSL_VERSION); print('zlib:', zlib.ZLIB_VERSION); print('SQLite:', sqlite3.sqlite_version)"
    if ($LASTEXITCODE -ne 0) {
        throw 'The selected Python runtime is missing working SSL, zlib, or SQLite support. Repair/reinstall CPython before continuing.'
    }

    if (Test-Path $VenvPath) {
        if (-not $UseExistingVenv) {
            throw 'A project .venv already exists. It was not changed. Re-run with -UseExistingVenv only if you explicitly want to reuse and update that environment.'
        }
        if (-not (Test-Path $VenvPython)) {
            throw 'The existing .venv is not a usable Windows virtual environment. It was not overwritten or removed; preserve or move it yourself before creating a replacement.'
        }
        & $VenvPython -c "import sys; print('Existing venv:', sys.version); raise SystemExit(0 if sys.implementation.name == 'cpython' and sys.version_info >= (3, 11, 5) and sys.version_info[:2] == (3, 11) else 1)"
        if ($LASTEXITCODE -ne 0) {
            throw 'The existing .venv is not CPython 3.11.5+ in the 3.11 series. It was not changed.'
        }
    }
    else {
        & py -3.11 -m venv $VenvPath
        if ($LASTEXITCODE -ne 0) {
            throw 'Could not create the project-local .venv.'
        }
    }

    & $VenvPython -c "import sys; print('Project interpreter:', sys.executable); print('Version:', sys.version); raise SystemExit(0 if sys.implementation.name == 'cpython' and sys.version_info >= (3, 11, 5) and sys.version_info[:2] == (3, 11) else 1)"
    if ($LASTEXITCODE -ne 0) {
        throw 'The project virtual environment does not meet the CPython 3.11.5+ requirement.'
    }
    & $VenvPython -c "import ssl, zlib, sqlite3; print('OpenSSL:', ssl.OPENSSL_VERSION); print('zlib:', zlib.ZLIB_VERSION); print('SQLite:', sqlite3.sqlite_version)"
    if ($LASTEXITCODE -ne 0) {
        throw 'The project virtual environment is missing required standard-library modules.'
    }

    & $VenvPython -m pip install --upgrade pip
    if ($LASTEXITCODE -ne 0) {
        throw 'pip bootstrap update failed.'
    }
    & $VenvPython -m pip install -r (Join-Path $RepoRoot 'requirements-lock.txt')
    if ($LASTEXITCODE -ne 0) {
        throw 'Dependency installation failed. The existing environment was preserved; inspect the pip error before retrying.'
    }
    & $VenvPython -m pip check
    if ($LASTEXITCODE -ne 0) {
        throw 'pip check found dependency conflicts.'
    }
    & $VenvPython -c "import sqlcipher3.dbapi2, keyring, leadlift.theme, leadlift.restore, leadlift.key_management; print('SQLCipher, keyring, theme, restore and key-management imports passed.')"
    if ($LASTEXITCODE -ne 0) {
        throw 'One or more LEADLIFT imports failed.'
    }

    & $VenvPython (Join-Path $RepoRoot 'run.py') preflight
    if ($LASTEXITCODE -ne 0) {
        throw 'Runtime dependencies are installed, but LEADLIFT preflight is blocked. Review its safe diagnostics; do not bypass the OS keyring requirement.'
    }

    Write-Host 'Windows source setup completed. No database was initialized and no administrator was created.'
    Write-Host 'Next: .\.venv\Scripts\python.exe run.py create-admin, then .\scripts\run_windows.ps1'
}
finally {
    Pop-Location
}
