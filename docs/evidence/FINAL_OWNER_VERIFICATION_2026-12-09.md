# LEADLIFT — Final Verification and Windows Owner Acceptance

**Assessment date:** 2026-12-09 UTC. **Current disposition:** IN PROGRESS; no acceptance decision has been made yet. This report is new for the present verification phase. The prior remediation acceptance report remains unchanged at `docs/evidence/FINAL_REMEDIATION_ACCEPTANCE_2026-12-09.md`.

## Phase 0 — Baseline before verification work

- Repository: `the repository root`.
- `origin`: `https://github.com/solomonogunyeye/intelligent-lead-management-system.git` for fetch and push.
- Active branch: `arena/45cf44a2-intelligent-lead-management-sy`.
- HEAD: `eb72e5d50beb6714455b8351e8490af8af953b1b` (branch note identifies base as same `master` commit).
- Read-only `git ls-remote --heads origin` reports the matching feature ref at `6fda149719e4f61c3c5608822d98e2db65ae5821` and `master` at `eb72e5d50beb6714455b8351e8490af8af953b1b`. The feature commit object is not available locally; graph relationship cannot be established without fetching, which is not being done.
- Worktree at phase start: 18 modified tracked paths, 68 untracked paths, no staged paths and no deletions (86 changed paths total). Preserve every path; no cleanup/reconciliation operation is authorized.
- The earlier baseline inventory is also recorded at `docs/evidence/BASELINE_PRESERVATION_REPORT_2026-12-09.md`.
- Project instructions search found `pyproject.toml` and `requirements-lock.txt`; no `AGENTS.md` or `CONTRIBUTING.md` was found in the parent tree. The preceding report records no approved skills registry available and no skills applied.
- The previous remediation report says 721 tests passed under CPython 3.11.2, below the project minimum `>=3.11.5`; this is not supported-environment acceptance.

No files other than this new report have been changed in this phase as of the baseline record. No branch switch, reset, rebase, merge, stash, clean, deletion, commit, tag or push has occurred. Windows checkout remains inaccessible unless new evidence becomes available.

## Phase 1 — Supported Python environment

**Not achieved.** Only `/usr/bin/python` / `/usr/bin/python3.11` was present. Identity from the available interpreter:

- Executable: `/usr/bin/python`
- Runtime: CPython `3.11.2` (`GCC 12.2.0`, build dated 2026-04-08)
- Architecture: `x86_64`, 64-bit, `linux-x86_64`
- Project requirement: `requires-python = ">=3.11.5"`
- No `python3.12`, `python3.13`, `uv`, `pyenv`, conda/micromamba, or other interpreter was preinstalled; the previous `.venv` was not present in this phase. System Python had no pytest, Streamlit, SQLCipher, Argon2, keyring, Pydantic or pip-audit modules. The Debian-managed system environment rejected package installation under PEP 668; it was not overridden.

An isolated tool venv was created under `/tmp/leadlift-uv-tool` using pinned `uv==0.13.14`; this did not install or replace system Python. Attempts to install managed CPython 3.11.9 under the ignored workspace cache failed:

1. `/tmp/leadlift-uv-tool/bin/uv python install 3.11.9 --install-dir .cache/leadlift-python --no-bin` — exit 2, GitHub release download failed with TLS `UnknownIssuer`.
2. `/tmp/leadlift-uv-tool/bin/uv --system-certs python install 3.11.9 --install-dir .cache/leadlift-python --no-bin` — exit 2, retry ended with TLS handshake EOF.

No system interpreter was modified. No CPython was built from source; the project runtime policy documents missing build prerequisites, and the prior source-build attempt is already recorded as unsuccessful. A supported-runtime install or test run is therefore **blocked** in this environment.

## Phase 2 — Dependency lock investigation

The issue is **not an unavailable package or a misconfigured package index**. Evidence:

- The only explicit `soupsieve` lock pin is `requirements-lock.txt:80`: `soupsieve==4.0.0`.
- `pyproject.toml` includes `beautifulsoup4` as an optional dependency in `browser` and `gmail` extras. The PyPI metadata for `beautifulsoup4==4.15.0` states `Requires-Dist: soupsieve>=1.6.1`; it does not itself require exactly 4.0.0.
- PyPI JSON for `soupsieve==4.0.0` reports the release exists and has `Requires-Python: >=3.11.5`. The configured pip source had no explicit index override (`pip config list` empty; no PIP index environment variables were present).
- On CPython 3.11.2, `pip index versions soupsieve` omitted versions requiring Python >=3.11.5. When explicitly instructed to ignore Python compatibility for **metadata/download inspection only**, the same index listed 4.0.0 and downloaded its wheel. A disposable Python 3.11.2 venv’s normal dry-run explicitly said it ignored `4.0.0` because `Requires-Python >=3.11.5`; the `--ignore-requires-python` dry-run said it would install it. No such ignored-requirements installation was performed.
- `docs/RUNTIME_AND_DEPENDENCY_POLICY.md` and the release checkpoint identify 4.0.0 as the selected security pin after the older SoupSieve advisory. The minimum Python requirement and this pin are aligned. The lock pin is a deliberate exact lock constraint, even though the upstream Beautiful Soup range is broader.
- No dependency pin was changed. Replacing it with another version would be unnecessary and could change the security-reviewed dependency set.

A target-metadata resolution was also run (not an installation):

`/tmp/leadlift-uv-tool/bin/uv --system-certs pip compile --python-version 3.11.9 --python-platform x86_64-pc-windows-msvc -o /tmp/leadlift-resolved-lock-windows.txt requirements-lock.txt`

Exit 0; uv resolved 93 packages, including SoupSieve 4.0 (normal version normalization) and Windows-only transitive `colorama`. It warned the managed 3.11.9 interpreter could not be downloaded and 3.11.2 would be used to build dependencies. Therefore this proves metadata resolution for the declared target, **not** actual installability, wheel loading, SQLCipher compilation or Windows compatibility. A corresponding hash-bearing candidate was generated only in `/tmp`:

`/tmp/leadlift-uv-tool/bin/uv --system-certs pip compile --python-version 3.11.9 --python-platform x86_64-pc-windows-msvc --generate-hashes -o /tmp/leadlift-resolved-lock-windows-hashes.txt requirements-lock.txt`

Exit 0, 93 resolved packages with hashes. The repo’s existing `requirements-lock.txt` was not overwritten or supplemented; it remains a pins/constraints list, not a verified hash lock.

## Phase 3 — Automated tests, install, audit

No test suite was run in this phase because the only runtime is unsupported and pytest/application dependencies are absent. The prior report’s 721 passes are **not** promoted to supported-environment acceptance and were not repeated. No failures or skips were generated in this phase because no pytest command ran.

A real install was not claimed. Attempting `pip install --dry-run` with system Python returned PEP 668 `externally-managed-environment` before resolving and made no changes. A disposable `/tmp` venv was used only for a focused resolver comparison of the SoupSieve pin.

Dependency advisory checks were run using isolated `pip-audit==2.10.1` in `/tmp/leadlift-uv-tool`, without installing project dependencies:

| Command | Exit/result | Limitation |
|---|---|---|
| `/tmp/leadlift-uv-tool/bin/python -m pip_audit -r requirements-lock.txt --disable-pip --no-deps` | 0; no known vulnerabilities in the 92 listed pins. | No dependency resolution; this is a pin advisory scan. |
| `/tmp/leadlift-uv-tool/bin/python -m pip_audit -r /tmp/leadlift-resolved-lock-windows.txt --disable-pip --no-deps` | 0; no known vulnerabilities in the 93 metadata-resolved Windows-target package set. | Resolver output only; no supported interpreter installation or wheel/runtime validation. |
| `/tmp/leadlift-uv-tool/bin/python -m pip_audit -r /tmp/leadlift-resolved-lock-windows-hashes.txt --disable-pip --no-deps` | 0; no known vulnerabilities. | Same metadata candidate; `pip-audit` warns `--no-deps` skips resolution. |

Compilation and source-level static assertions were possible without application imports:

- `python -m compileall -q leadlift run.py tests` — exit 0 (syntax check only).
- `git diff --check` — exit 0.
- A stdlib-only assertion script verified `auth.py` and `ui.py` do not inspect either environment variable, `ui.main()` invokes and gates on preflight, the auth test principal is explicit context injection used by fixtures, and authentication keyring lookup calls `is_backend_for_platform` — printed `static_security_invariants=PASS`, exit 0. This is source inspection, not an executable security test.

## Phase 4 — Independent security regression source review

Current source review confirms these previously reported implementation properties:

- `leadlift/auth.py` does not read `LEADLIFT_TESTING` or `PYTEST_CURRENT_TEST`; no auth helper grants access based on either variable.
- `leadlift/preflight.py` treats `LEADLIFT_TESTING=1` as an unsafe startup configuration, not an authentication grant. `PYTEST_CURRENT_TEST` is absent from production UI source.
- `leadlift/ui.py` calls `_startup_preflight_report()`, stops if preflight raises or is not ready, and only then checks authentication/renders the sign-in form. No test-marker branch skips that gate.
- Test identity uses an explicit private `ContextVar`; pytest fixtures set it in test setup and reset it in teardown. Tests also patch auth/preflight dependencies under fixture scope; `tests/conftest.py` does not set `LEADLIFT_TESTING`.
- `_session_is_valid()` requires a server registry entry matching session ID, username, fingerprint and issue time, validates finite/ordered timestamps and expiry, and rechecks the stored password-hash fingerprint. `logout()` removes the token from `_ACTIVE_SESSIONS` and clears `leadlift_*` session state.
- `auth.get_credential_store()` and `leadlift.key_management.get_secure_backend()` both call `is_backend_for_platform()`; unavailable or mismatched backends raise safe errors. Key management validates 32-byte hexadecimal key material and has no plaintext/environment fallback.

This is a source-level confirmation. The previous 45-focused/721-full test totals remain prior-run evidence only. No runnable package environment was available to independently execute the security regression tests in this phase. Static source checks do not establish real browser/session-cookie, Windows Credential Manager, or adversarial runtime behavior.

## Phase 5 — Windows owner acceptance status and executable procedure

**Not executed.** `$env:USERPROFILE\LEADLIFT` is not available in this environment (`test -e` check failed). No Windows interpreter, Credential Manager, owner account, app process, database, Brave session, or Windows logs were inspected. No Windows result is marked PASS.

Use the existing detailed diagnostic guidance in `docs/WINDOWS_OWNER_VERIFICATION_REPORT.md` and `docs/BRAVE_SIGNIN_TROUBLESHOOTING.md`. The following exact owner-run acceptance flow keeps workflow testing isolated from the owner’s active DB. It does not recreate the admin or overwrite a stored key. First-use initialization may create a DB encryption key only if none is already provisioned; if that is not acceptable, stop before `init-db` and report the key-presence status without showing its value.

### A. Verify existing runtime and readiness; do not reinstall

First check that the app ports are free; if either is already listening, do not stop another process or launch a duplicate:

```powershell
Get-NetTCPConnection -LocalPort 8501,8502 -State Listen -ErrorAction SilentlyContinue |
    Select-Object LocalAddress,LocalPort,OwningProcess
```

In PowerShell:

```powershell
Set-Location '$env:USERPROFILE\LEADLIFT'
$py = '.\.venv\Scripts\python.exe'
& $py --version
& $py -c "import sys,platform,struct; print(sys.executable); print(platform.python_implementation(), sys.version); print(platform.machine(), struct.calcsize('P')*8)"
& $py -m pip check
& $py .\scripts\verify_windows_keyring.py
& $py .\run.py preflight
```

Expected: CPython >=3.11.5, `pip check` has no broken requirements, keyring smoke test reports PASS and removes its temporary random probe, preflight READY or READY WITH OPTIONAL LIMITATIONS. Do not run `setup_windows.ps1`, install packages, `create-admin`, or password rotation as part of acceptance. If any check blocks, preserve its safe output and stop; never bypass.

### B. Prove direct-startup env flags cannot grant access

Only after confirming no other local app uses port 8502, use a second PowerShell window from the repo root:

```powershell
$env:PYTEST_CURRENT_TEST = 'owner-spoof-check'
$env:LEADLIFT_TESTING = '1'
& .\.venv\Scripts\python.exe -m streamlit run .\leadlift\ui.py --server.address 127.0.0.1 --server.port 8502 --server.headless true --server.enableCORS true --server.enableXsrfProtection true
```

Open `http://127.0.0.1:8502`. Expected: LEADLIFT displays preflight UNSAFE/BLOCKED and never grants workspace access; do not enter real credentials. Stop with Ctrl+C. Then:

```powershell
Remove-Item Env:LEADLIFT_TESTING -ErrorAction SilentlyContinue
# Keep PYTEST_CURRENT_TEST set for this separate direct-startup check.
& .\.venv\Scripts\python.exe -m streamlit run .\leadlift\ui.py --server.address 127.0.0.1 --server.port 8502 --server.headless true --server.enableCORS true --server.enableXsrfProtection true
```

If preflight is ready, expected first screen is sign-in, not workspace; submit one synthetic invalid password and verify generic denial. Stop with Ctrl+C, then run `Remove-Item Env:PYTEST_CURRENT_TEST -ErrorAction SilentlyContinue`. This check is local only. If the owner cannot safely run this second process, leave direct-startup verification pending.

### C. Exercise real existing admin and workflows on an isolated synthetic DB

Do not use the normal production DB path for this workflow. In a fresh PowerShell window, set unique temporary paths and verify they do not already exist:

```powershell
Set-Location '$env:USERPROFILE\LEADLIFT'
$py = '.\.venv\Scripts\python.exe'
$testRoot = Join-Path $env:TEMP ('LEADLIFT-acceptance-' + [guid]::NewGuid().ToString('N'))
$db = Join-Path $testRoot 'synthetic.db'
$backup = Join-Path $testRoot 'backups'
if ((Test-Path $db) -or (Test-Path $testRoot)) { throw 'Choose a new unique temporary test path; do not overwrite.' }
$env:DATABASE_PATH = $db
$env:BACKUP_DIR = $backup
& $py .\run.py preflight
```

Only if the temp target is new and preflight passes, run `& $py .\run.py init-db`; this initializes the synthetic temp DB, not the owner DB. It will reuse an existing database key if present; on first-ever DB initialization, it can create a new persistent DB-key entry, but does not replace a present one. If that first-use key creation is not acceptable, stop before init. Then run `& .\scripts\run_windows.ps1` and sign in with the existing admin credentials locally (never disclose them).

Using only synthetic names/contact details, exercise: create, view, edit and delete a lead; search/filter; pipeline/status transition; follow-up schedule/complete; note/activity history; CSV preview/import/export; dashboard/reporting. Do not connect external integrations or send messages. Record PASS/FAIL/NOT RUN for every operation.

Create and inspect an encrypted backup in the temp backup folder. Add a second synthetic record after backup, then stop the first app. For a distinct restore target, change only the temporary `DATABASE_PATH` as follows; do not proceed if the path exists:

```powershell
$restoreDb = Join-Path $testRoot 'restore-target.db'
if (Test-Path $restoreDb) { throw 'Restore target already exists; choose another new path.' }
$env:DATABASE_PATH = $restoreDb
& $py .\run.py preflight
# Only if READY and the target is still absent:
& $py .\run.py init-db
& .\scripts\run_windows.ps1
```

If port 8501 became occupied, stop rather than interrupting the other process; mark the launcher portion pending. In the UI restore the backup from the first temp DB **into the separate restore-target DB**. Verify the pre-backup synthetic record exists, the post-backup record does not, the rollback copy exists, and the original source DB still retains both source records. Stop/restart the app on the restore target and verify persistence and SQLCipher integrity. Never restore to the owner DB.

After stopping the app, run this temporary read-only SQLCipher check. It prints no key or database data:

```powershell
$env:LEADLIFT_ROOT = (Get-Location).Path
$verifyScript = Join-Path $testRoot 'verify_sqlcipher.py'
@'
import os, sys
from pathlib import Path
sys.path.insert(0, os.environ['LEADLIFT_ROOT'])
import sqlcipher3.dbapi2 as sqlcipher
from leadlift.key_management import get_db_key
path = Path(os.environ['DATABASE_PATH']).resolve()
if path.read_bytes()[:16] == b'SQLite format 3\x00':
    raise SystemExit('FAIL: plaintext SQLite header')
conn = sqlcipher.connect(path.as_uri() + '?mode=ro', uri=True)
try:
    key = get_db_key()
    conn.execute(f'''PRAGMA key = "x'{key}'"''')
    cipher = conn.execute('PRAGMA cipher_version').fetchone()
    integrity = conn.execute('PRAGMA integrity_check').fetchone()[0]
    if not cipher or not cipher[0] or integrity != 'ok':
        raise SystemExit('FAIL: SQLCipher or integrity verification failed')
    print('PASS: SQLCipher active; integrity ok; encrypted header confirmed')
finally:
    conn.close()
'@ | Set-Content -LiteralPath $verifyScript -Encoding utf8
& $py $verifyScript
```

Expected: one PASS line only. The key value remains in process memory and is never printed. Do not capture the database file or SQL output.

After the server stops, clear only the temporary process environment variables; do not delete, rename or overwrite existing owner DB/keyring data:

```powershell
Remove-Item Env:DATABASE_PATH,Env:BACKUP_DIR -ErrorAction SilentlyContinue
```

Keep the generated synthetic folder until owner review is complete; it contains no real customer data. The application may have created a separate backup-key entry on first backup; do not remove it during this verification.

## Phase 6 — Brave browser crash

The current sign-in source uses Streamlit forms/inputs, submission/rerun, and static inline CSS/branding. No custom `components.html`, inline script or sign-in JavaScript was found. Static review cannot establish crash cause. No Brave executable, Windows Reliability Monitor/Event Viewer, crash report, owner PowerShell log or UI session was available. **Brave process exit remains unresolved.** Use the procedure in `docs/BRAVE_SIGNIN_TROUBLESHOOTING.md`: note Windows/Brave versions and exact step/time; determine whole-process vs tab exit and whether PowerShell remains; check Reliability Monitor and Event Viewer Application Error (faulting module/code); review `brave://crashes` if available; capture only redacted console/network summaries. Do not upload dumps, disable security features, alter the profile, or install a browser.

## Phase 7 — Final disposition

**Verdict: NOT ACCEPTED.** The prior auth/security remediation remains in place and source-review checks are consistent with the intended fix. However, this phase could not establish a supported CPython runtime, install/run dependencies, repeat the tests, execute Windows owner acceptance, verify native keyring behavior, or reproduce/diagnose Brave. `soupsieve==4.0.0` is a real PyPI release compatible with the project’s declared minimum; its earlier failure was caused by the local 3.11.2 interpreter filtering a package requiring >=3.11.5, not an index outage. No pin change is warranted. A target-metadata dependency resolution and no-deps vulnerability scans passed but are not an installed supported-runtime verification.

Required next evidence: provide an accessible CPython >=3.11.5 runtime/build environment or have the owner run the exact Windows procedure above from the existing installation and return only redacted PASS/FAIL output. Then rerun the full suite and `pip check` in that supported environment. Brave remains pending unless reproducible or reliable crash evidence is supplied. Production remains unauthorized.

## Skills, affected files, and deviations

- No approved skills catalog was found; no skills were consulted/applied and no skill files were changed.
- New file created in this phase: `docs/evidence/FINAL_OWNER_VERIFICATION_2026-12-09.md` (this report). No source code, dependency pin, or prior report was changed. Existing 18 tracked modifications and 68 prior untracked files were preserved. This report adds one untracked file; final inventory at report time is 18 tracked modifications, 69 untracked paths, 0 staged, 0 deleted.
- Temporary tooling/metadata files were created only under `/tmp`; the failed managed-Python attempt targeted `.cache/leadlift-python` (ignored cache), and no supported Python executable was successfully installed. No production app, hosting infrastructure, system Python, Windows owner files, user DB or credentials were modified.
- No commit, tag, push, branch switch, reset, rebase, merge, stash, clean or deletion occurred.
- Commands and exit statuses are recorded in the phase sections above; no supported-runtime test command was executed.
