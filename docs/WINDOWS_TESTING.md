# Windows 11 owner testing (not Windows-verified in this repository)

This guide prepares an isolated source checkout for controlled owner testing. It does not assert that LEADLIFT has passed Windows acceptance or production release gates.

## Requirements

- 64-bit CPython **3.11.5 or newer in the Python 3.11 series**. Use the official Windows installer from [python.org/downloads/windows](https://www.python.org/downloads/windows/). Select the Python launcher (`py.exe`) and `pip`; installing for the current user is sufficient. Do not change global PATH unless you want to. Verify the installer SHA-256 against the checksum published for that exact release before running it.
- Windows Credential Manager must be accessible to the same Windows account running LEADLIFT.
- Network access to the configured Python package index is required for dependency installation. This current lock is a pinned package list, not a hash-locked transitive dependency closure.

Verify the interpreter and required runtime modules:

```powershell
py -3.11 --version
py -3.11 -c "import sys,ssl,zlib,sqlite3; print(sys.version); print(ssl.OPENSSL_VERSION,zlib.ZLIB_VERSION,sqlite3.sqlite_version); assert sys.implementation.name == 'cpython' and sys.version_info >= (3,11,5) and sys.version_info[:2] == (3,11)"
```

## Create the project-local environment

From the repository root, the setup script checks CPython, SSL/zlib/SQLite, creates `.venv` if absent, installs the pinned package list, checks imports and runs application preflight:

```powershell
.\scripts\setup_windows.ps1
```

The script never downloads or installs Python and never removes an existing virtual environment. If `.venv` already exists, it stops. To explicitly reuse a compatible Windows venv and update its package installation:

```powershell
.\scripts\setup_windows.ps1 -UseExistingVenv
```

Manual equivalent, if you prefer not to run the script:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe run.py preflight
```

The current sandbox cross-target download check found Windows CPython 3.11 wheels for every exact pin in `requirements-lock.txt`, including `sqlcipher3==0.6.5` (`cp311-win_amd64`) and `pywin32-ctypes==0.2.3` (`py3-none-any`). This used pip's `download --no-deps --only-binary` target selection; it confirms wheel availability only. It does **not** prove Windows dependency resolution, installation, import behavior, SQLCipher operation or runtime compatibility.

## Verify Windows Credential Manager

The project pins `pywin32-ctypes` for Windows so keyring's native `WinVaultKeyring` backend has its Windows Credential Manager API dependency; `keyring` only accepts the Windows backend on Windows. To verify actual persistence across a separate process using a temporary random test entry (never customer/key data):

```powershell
.\.venv\Scripts\python.exe scripts\verify_windows_keyring.py
```

Expected result is a PASS message stating the temporary item was retrieved by a second process and removed. A failure is a blocker: do not use a test double, plaintext file or environment variable as a workaround.

Then perform the LEADLIFT-specific lifecycle using controlled test data:

```powershell
.\.venv\Scripts\python.exe run.py preflight
.\.venv\Scripts\python.exe run.py create-admin
.\.venv\Scripts\python.exe run.py init-db
```

Close the terminal/process, open a new PowerShell session under the same Windows account, and run `run.py preflight` again. It should report the Windows Credential Manager backend and validate the existing SQLCipher database read-only without printing keys. Start the application, create only synthetic records, use the backup and restore UI against a disposable test copy, and verify records/integrity after restoration. Do not migrate valuable records until a separate backup/recovery drill is proven.

## Launch and shutdown

```powershell
.\scripts\run_windows.ps1
```

The launcher runs `run.py`, whose preflight is mandatory. It binds to `127.0.0.1` and Streamlit reports the local URL, normally `http://localhost:8501`. Stop it with **Ctrl+C** in that PowerShell window. Start again with the same command; the project-local `.venv` and Windows Credential Manager entries persist.

Do not set `LEADLIFT_SERVER_ADDRESS=0.0.0.0` for ordinary owner testing. Do not set `LEADLIFT_TESTING=1` outside automated pytest.

## Data locations in the current source checkout

The launcher currently sets the database to `<checkout>\leadlift\data\leadlift.db`. Default backups are under `<checkout>\leadlift\data\backups`; default logs are under `<checkout>\leadlift\data\logs`. These files are ignored by Git. Protect the checkout and backups as sensitive data. This is the current source-launch layout, not a finalized per-user installer data-directory policy.

## Safe error reporting

When preflight blocks, copy its safe summary and the command you ran. Do not send passwords, Credential Manager exports, database files, customer records, API tokens, or raw key values. Windows 11, Windows Credential Manager, SQLCipher and this guide have **not been exercised on a Windows machine by this remediation**; report any failure before continuing.
