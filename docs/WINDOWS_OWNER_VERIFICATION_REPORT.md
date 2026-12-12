# Windows owner verification report

**Assessment date:** 2026-12-09 UTC.
**Windows checkout:** `$env:USERPROFILE\LEADLIFT` was not accessible to this audit.
**Evidence type:** owner-reported facts in the request; no Windows output files/transcripts were supplied. No owner password was requested, recorded or reproduced.

## Owner-reported setup evidence

The user reports Windows 11, CPython 3.11.9, an existing project `.venv`, 92 locked dependencies, `pip check` success, SQLCipher encrypted create/reopen/integrity success, Windows keyring round-trip success, and successful administrator creation. The setup script did **not** initialize the application DB. These facts are recorded as **reported, not independently verified**. The administrator account already exists; do not rerun `create-admin`, change credentials or reinstall dependencies as part of verification.

## Completion status by gate

| Gate | Status from evidence currently available | What remains |
|---|---|---|
| Setup | Owner reports completed. No command output or artifact available here. | Preserve existing `.venv`; no reinstall needed. If setup evidence is retained, share only redacted summaries. |
| Dependency installation / count | Owner reports 92 distributions installed. | Verify only with `python -m pip list` if needed; do not claim lock resolution/audit from count alone. |
| `pip check` | Owner reports pass. | No output available to independently confirm. |
| SQLCipher disposable encrypted round trip | Owner reports pass. | Does not establish application DB initialization, migration, backup or restore. |
| Credential Manager round trip | Owner reports pass. | Determine whether separate-process and cross-restart checks were both done; preserve the existing admin entries. |
| `run.py preflight` | Not established by supplied evidence. | Run once when server is not already running; preserve any BLOCKED/UNSAFE result. |
| Administrator provisioned | Owner reports yes. | Do not recreate or rotate; test sign-in using already-held credentials. |
| Application database initialized | Reported not initialized by setup; later init status unknown. | Inspect/run the normal preflight and `init-db` only after confirming no running instance and reading the safe preflight result. Do not delete/replace files. |
| App startup/login/logout/core flows | No evidence supplied. | Follow sequence below with synthetic customer/inquiry records. |
| Backup/restore/restart persistence | No evidence supplied. | Use an explicitly disposable/synthetic test database and verify rollback/integrity before any real records. |
| Brave full-process crash | Reported by owner; cause and reproduction evidence absent. | Follow `docs/BRAVE_SIGNIN_TROUBLESHOOTING.md`; not resolved by setup checks or AppTest. |

## Safe next PowerShell sequence

From the owner checkout root. First check whether `127.0.0.1:8501` is already listening; if so, do not start another instance. Keep the existing app and database untouched.

```powershell
# Confirm the existing interpreter (no package install or venv recreation)
.\.venv\Scripts\python.exe --version
.\.venv\Scripts\python.exe -c "import sys,ssl,zlib,sqlite3; print(sys.version); print(ssl.OPENSSL_VERSION,zlib.ZLIB_VERSION,sqlite3.sqlite_version)"

# Readiness only; no database initialization or migration
.\.venv\Scripts\python.exe run.py preflight
```

If and only if preflight is READY/READY WITH OPTIONAL LIMITATIONS, no LEADLIFT process is active, and the application database has not already been initialized, initialize the database without recreating the account:

```powershell
.\.venv\Scripts\python.exe run.py init-db
```

Then launch the existing local server once:

```powershell
.\scripts\run_windows.ps1
```

Keep the PowerShell process open. Open `http://127.0.0.1:8501` in Brave. Do not set `LEADLIFT_SERVER_ADDRESS=0.0.0.0` and do not bypass preflight.

### Synthetic workflow verification

1. Record Brave version from `brave://version` and Windows build.
2. Open and refresh the sign-in page; verify the whole browser remains open.
3. Submit a synthetic invalid password once; confirm a generic error and no browser exit.
4. If that succeeds, sign in with the pre-existing administrator credentials already held by the owner. Do not disclose them in evidence.
5. Create a synthetic customer and inquiry, edit fields/status, use search/filter, create and complete a follow-up, inspect templates/drafts, and verify no message is sent automatically.
6. Create an encrypted backup. Restore only in a disposable test environment or after a separate confirmed backup of the synthetic test state. Verify expected records and SQLCipher integrity after restore.
7. Sign out and confirm protected content is no longer shown; close/relaunch the app, sign in again, and verify persistence.
8. Stop with Ctrl+C in the original PowerShell window.

Report each step PASS/FAIL/NOT RUN with local time and safe error text. Do not send credentials, cookie/session values, keyring exports, DBs, backups, customer data or full HAR/crash dumps. For any Brave process exit, record timestamp, step, whether PowerShell stayed alive, Brave version, relevant redacted Event Viewer/Reliability Monitor fields, and any safe terminal error.

## Scope boundary

The owner reported setup/keyring/database primitive checks, but no app-level Windows sign-in, business workflow, backup/restore, Brave compatibility, or production hosting test is established here. This is owner verification preparation, not a claim of release acceptance.

## Remediation follow-up: auth bypass and backend parity

The accessible Linux checkout now rejects environment-driven test authentication and runs preflight from direct Streamlit startup. The app code also requires OS-native backend family matching for the administrator verifier. These changes have not been verified on Windows. Preserve the existing account, `.venv`, DB and Credential Manager entries while checking them.

After normal launcher preflight succeeds, test the supported direct UI path on an alternate local port, with the existing environment values recorded first:

```powershell
# Use a second PowerShell window; do not set up/reinstall anything.
Set-Location '$env:USERPROFILE\LEADLIFT'
$env:PYTEST_CURRENT_TEST = 'owner-spoof-check'
$env:LEADLIFT_TESTING = '1'
& .\.venv\Scripts\python.exe -m streamlit run .\leadlift\ui.py --server.address 127.0.0.1 --server.port 8502 --server.headless true --server.enableCORS true --server.enableXsrfProtection true
```

Expected: Streamlit may start, but the application must render **LEADLIFT preflight: UNSAFE/BLOCKED** and must not show the authenticated workspace or grant access. In another browser tab visit `http://127.0.0.1:8502`; do not type real credentials into the blocked screen. Stop with Ctrl+C, then clear only the two temporary process variables in that PowerShell window:

```powershell
Remove-Item Env:PYTEST_CURRENT_TEST -ErrorAction SilentlyContinue
Remove-Item Env:LEADLIFT_TESTING -ErrorAction SilentlyContinue
```

To check that `PYTEST_CURRENT_TEST` alone does not skip security checks, repeat only after the first direct process has stopped, with `LEADLIFT_TESTING` absent. With successful preflight, expected first screen is the sign-in form (never workspace content); submit one synthetic invalid password and verify generic denial. Then use the supported launcher in the normal window and verify the existing administrator can sign in and sign out. Never capture or send the password.

Do not launch `run.py init-db`, `create-admin`, or `change-password` for this check. Do not test restoration against the owner's active database; use only the application's isolated synthetic test DB, and keep the original DB and backups untouched. A complete restore rehearsal and real Credential Manager cross-process/restart test are still pending.
