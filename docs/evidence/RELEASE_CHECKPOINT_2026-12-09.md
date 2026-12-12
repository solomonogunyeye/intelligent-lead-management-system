# Release checkpoint — 2026-12-09

## Decision

**NOT ACCEPTED — REMEDIATION OR VERIFICATION INCOMPLETE.** This checkpoint is a controlled owner-testing handover record, not production acceptance. Current code was tested on Linux only. Windows 11, real Windows Credential Manager persistence, SQLCipher database lifecycle/backup/restore on Windows, and browser-based owner workflows remain unverified. Do not describe the application as production-ready.

## Current verification in this workspace

- Full pytest suite: **706 passed** in 65.47 seconds after adding Windows setup/launcher/keyring smoke-test scripts, architecture/owner docs, and legacy backup-key compatibility coverage.
- `pip check`: passed in the current sandbox environment.
- Python `compileall` for `leadlift`, `run.py`, and `scripts`: passed.
- `git diff --check`: passed.
- Cross-target wheel availability for CPython 3.11.5 / Windows x64: exact pins in `requirements-lock.txt` downloaded as wheels, including `sqlcipher3==0.6.5` and `pywin32-ctypes==0.2.3`. This is package-index metadata/artifact evidence only, not Windows install/runtime evidence.
- `pip-audit -r requirements-lock.txt --disable-pip --no-deps`: no known vulnerabilities reported for the exact pins. This is advisory matching only; it does not resolve/install dependencies and the lock has no artifact hashes. A resolver-backed run on supported CPython was attempted but is blocked in this CPython 3.11.2 sandbox because SoupSieve 4.0.0 declares CPython >=3.11.5. Do not count this as a complete resolver/install audit.
- `soupsieve==4.0.0` resolves the previously identified CVE findings for the supported runtime. The source-version Windows wheel-availability check confirms this wheel exists for CPython 3.11.5 target selection.

## Windows status and owner next steps

`docs/WINDOWS_TESTING.md` documents the source-checkout workflow; `scripts/setup_windows.ps1` and `scripts/run_windows.ps1` are prepared but not executed in PowerShell. `scripts/verify_windows_keyring.py` exercises the native Windows keyring backend across processes and cleans up a temporary test-only credential, but is not run in this Linux sandbox. Owner must run the setup script and credential smoke test on a Windows 11 machine using 64-bit CPython 3.11.5+, then perform preflight, admin/database initialization with synthetic data, app stop/restart in a separate process, and disposable encrypted database/backup/restore validation. Report any blocker before using customer records.

Required owner commands are in `docs/WINDOWS_TESTING.md`; the primary sequence is:

```powershell
.\scripts\setup_windows.ps1
.\.venv\Scripts\python.exe scripts\verify_windows_keyring.py
.\.venv\Scripts\python.exe run.py preflight
.\.venv\Scripts\python.exe run.py create-admin
.\.venv\Scripts\python.exe run.py init-db
.\scripts\run_windows.ps1
```

## AI scope decision

The provider-neutral, local-first/cloud-optional AI requirement is recorded separately in `docs/FUTURE_HYBRID_AI_ARCHITECTURE.md`. No provider, API, model download, AI dependency, workflow or provider behavior was implemented or changed. The future AI requirement does not alter this release checkpoint or block the Windows owner-testing milestone.

## Publication status

No commit or push has been made. The working tree contains substantial existing remediation changes from before this checkpoint as well as current owner-testing documents/scripts. Review and stage only intended, verified files; do not include databases, secrets, virtual environments or customer data. Production acceptance remains pending all applicable independent verification.
