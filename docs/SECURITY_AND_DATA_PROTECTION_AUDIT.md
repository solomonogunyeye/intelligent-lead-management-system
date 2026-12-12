# LEADLIFT security and data-protection audit

**Assessment date:** 2026-12-09 UTC. **Method:** static source review plus historical reports; no live Windows/browser/security test. See scope caveats at end.

## Security posture summary

Security controls exist for a **local, single-administrator** application: OS keyring credential storage, Argon2id password verifier, Streamlit server-side session state, authenticated public DB scopes, SQLCipher, fail-closed preflight, backup/restore checks, and browser URL request controls. That is not equivalent to a production multi-user web security boundary. This audit found no evidence that credentials are placed in browser localStorage/sessionStorage, and no customer-field values were found passed to the currently scanned constant-only `unsafe_allow_html` uses. This limited source review is not a full XSS or penetration assessment.

**Decision:** local testing may continue under owner safeguards, but internet-facing production is not approved. API-scoped authorization/audit and request isolation were added in a later implementation pass; security acceptance remains blocked by Windows/Brave verification, supported-runtime validation, full application-wide operation/audit coverage, lack of production identity/secret infrastructure, and no deployment threat test. The ambient authentication/preflight bypass described in the initial audit was removed in this remediation and has focused automated regression coverage; this does not establish Windows or production acceptance.

## Authentication and sessions

### Observed controls

- `leadlift/auth.py` stores administrator username and Argon2id verifier through keyring interfaces; password policy is 14–1024 characters.
- Login has account/global in-memory failure counters, generic false results, dummy hash for unknown username, and constant-time username comparison.
- Streamlit session state contains identity, random session token, issue/last-seen timestamps and password-verifier fingerprint; idle/absolute expiry and verifier-change invalidation are checked. Logout clears `leadlift_*` state.
- `leadlift/ui.py` shows password input with password semantics by default, a visibility toggle, and generic failed-login feedback. Password input is submitted through Streamlit, not intentionally persisted in browser storage.

### Findings / limits

1. **Remediated locally: ambient test bypass removed.** Authentication does not inspect `LEADLIFT_TESTING` or `PYTEST_CURRENT_TEST`; all Streamlit UI startup paths run preflight. A process-local test principal is available only through explicit context injection used by pytest fixtures, and the UI test fixtures inject preflight responses separately. Tests cover each environment variable alone and together, malformed/forged session state, logout invalidation, direct UI startup and context teardown. The test fixture is not production authorization and is not environment activated. Focused tests passed in the sandbox's CPython 3.11.2, which is below the declared supported minimum; real Windows keyring/browser verification remains pending. The original issue was local process configuration control, not evidence of remote exploitability.
2. **Throttle is process-local.** Counters reset with process restart and do not coordinate workers; adequate only as a limited local guard, not production abuse control.
3. **No individual user/account lifecycle.** The one admin has full-workspace access. No MFA, per-user recovery, role policy, or tenant isolation.
4. **Cookie/session properties are not independently configured or verified through a proxy.** Streamlit session behavior must be tested against the selected Streamlit version and actual TLS ingress before hosted deployment.
5. **Remediated locally: keyring backend consistency.** `auth.get_credential_store()` now calls the same OS-specific `is_backend_for_platform()` policy used by database-key operations. A mismatch fails closed; focused fake-backend tests cover platform mismatch. Native Windows Credential Manager operation remains pending owner verification.

### Authorization

`get_db()` and `get_connection()` enforce an authenticated workspace principal; backup and restore functions add authorization calls. This is a valuable service/data boundary for the single-admin model. The `authorize(operation, resource, record_id)` function validates values against broad allowed sets, not a role-permission matrix. It does not implement record ownership or tenant checks; this matches the declared single-admin product limitation but must not be represented as multi-user authorization. Audit does not find a proof that every read/export/credential configuration operation writes an audit event; the historical report itself calls this incomplete. Direct private `_connect_db` and system migration helpers are internal and must remain inaccessible from request handlers except through authenticated/system call paths.

## SQLCipher, keys, migrations and recovery

### Observed implementation

- `leadlift/key_management.py` allows explicit backend module/class identities, checks platform match for DB key access, validates 32-byte hex keys, and has no plaintext fallback.
- `leadlift/preflight.py` creates a disposable encrypted SQLCipher DB, checks cipher availability, closes/reopens, verifies content/integrity, then removes it. Existing encrypted DB validation uses read-only mode and fails closed on missing keys.
- `leadlift/db.py` migration now distinguishes plaintext SQLite by its exact header, checks integrity, stages a SQLCipher replacement, verifies it, and preserves the original plaintext backup without overwriting an existing backup. SQLCipher open failures no longer automatically imply plaintext.
- Backup creation uses SQLite online backup into SQLCipher with a distinct backup key, then checks integrity/foreign keys before promotion. Restore validates location/symlink/name, inspects integrity/schema, stages/migrates, checks integrity/foreign keys, creates an encrypted rollback copy and replaces target atomically within a process-local lock.
- Backup reader in published tree uses existing backup key then existing DB key for legacy compatibility and read-only open. Do not assume credential persistence/legacy recovery until Windows tests complete.

### Findings / limits

- Database key rotation is not implemented as an operational, tested lifecycle; recovery-bundle code is separate and needs its own full key loss/restore acceptance. Do not rotate/delete keys manually.
- Windows filesystem ACLs are not proven by POSIX `chmod(0o600)` logic. The OS account ACL and backup ACL must be assessed on Windows.
- Database lifecycle locks are process-local; another process can race migration/backup/restore. The owner guide says stop all other LEADLIFT instances before restore; hosted deployment must use one app process and reliable volume semantics or redesign database/coordination.
- The preflight scratch DB deletion and backup temporary-file cleanup are source-level behaviors, not Windows crash/power-loss proof. A failed cleanup can leave sensitive encrypted temp files; operational cleanup needs safe diagnostics.
- SQLite backups and DB keys stored on the same host do not alone provide disaster recovery. No off-host backup, key escrow/recovery drill, RPO/RTO or host-loss test is evidenced.

## Web application security

### API controls added in this implementation

The optional API in `leadlift/api.py` is loopback-only and validates Host headers. Its random bearer token is displayed once; only a digest plus scopes, issue time and a 90-day expiry are held in the OS keyring. Provision, rotation and revocation are CLI operations. It has per-peer/per-credential in-process rate limits, request-target/body caps, data-minimized audit events and non-reflective JSON errors. Read, write, import and export scopes are checked on protected routes; repository and workspace mutation boundaries recheck API token capabilities. The API request principal/scopes and operation context are request-local, reset in `finally`, and do not make `auth.is_authenticated()` true for a Streamlit browser session. Database access from API context requires an authorized operation context.

The API supports the locally documented read/write/import/export routes but is not production/remote accessible. The single active token means rotating credentials invalidates all existing API clients, and rate limits are process-local. Endpoint and security regression tests have been added but could not be executed in the current base interpreter because pytest/project dependencies are absent. These source changes do not establish cross-process/platform behavior or a security certification. See `API.md` for route and scope matrix.

- Launcher passes Streamlit XSRF and CORS protections and defaults to `127.0.0.1`. All-interface binding is explicit and warned; do not use it on a public interface.
- Production needs TLS termination, trusted host/origin policy, reviewed proxy headers/WebSockets, secure cookies, CSRF/Origin testing, security headers, edge rate limiting, central secrets, monitoring and an incident process. None is configured here.
- Code scan found `unsafe_allow_html=True` in constant branding/theme/sign-in markup, not direct customer content at those call sites. Dynamic outputs elsewhere still require systematic contextual escaping/XSS tests; no automated browser security scan or penetration test ran.
- SQL uses bound parameters in the reviewed domain modules; interpolated SQL in repository is built from fixed internal column/order fragments. F-string use for SQLCipher `PRAGMA key` uses validated hex key material. This is a targeted review, not a whole-program proof.
- File import paths are content-driven; test the actual upload boundaries, size caps, CSV formula neutralization, path checks and Windows filesystem behavior. Never place customer records or exports in Git.
- Browser extraction explicitly restricts requests and sanitizes content but remains vulnerable to DNS resolution TOCTOU unless OS/network egress is restricted. No live Chromium network policy run was available.

## Dependencies and secrets

A local `.venv` was created and project dependencies plus pytest/pip-audit were installed with interpreter metadata ignored only because the available CPython 3.11.2 is below the declared >=3.11.5 minimum. The repository lock could not be installed: it pins `soupsieve==4.0.0`, which the configured package index does not provide. An initial unconstrained install also attempted a NumPy source build and failed; an isolated install succeeded with `numpy==2.4.6`, but that is not a lock-reproducible or supported-runtime environment. Full tests ran in that unsupported environment; see the final remediation report for exact results. `pip-audit`/`pip check` are recorded separately with their limitations. User-reported Windows package setup remains owner-reported, not independently verified. No private values were requested or copied.

`.gitignore` in current local tree excludes virtualenvs, caches, DB files, logs and `.env`; recovery bundles/other sensitive file extensions must be reviewed before any future staging. The worktree is uncommitted; no staging or commit occurred in this audit.

## Required security work before acceptance

1. **Implemented locally:** remove reliance on spoofable test environment variables for production startup/auth bypass; regression tests pass in the local suite. Supported-runtime and Windows verification remain required.
2. Exercise authentication and DB access on Windows Credential Manager with actual separate processes, restart, expiration, logout and invalid credentials, without replacing administrator credentials.
3. Complete operation audit coverage and keep access policy explicitly single-admin until real user/tenant enforcement exists.
4. Complete SQLCipher migration, current/legacy backup restore and failure rollback on disposable synthetic Windows databases; independently verify backup/key recovery.
5. Decide production identity and KMS/secret handling, TLS/proxy/cookie/CSRF design, distributed rate limits and database topology before web hosting.
6. Run resolver-backed dependency/SBOM/security audit on CPython >=3.11.5, plus supported Windows build verification.
7. Run live browser/XSS/CSRF/authorization checks and retain only redacted evidence.

No production security certification, external penetration test, or independent code review is claimed.
