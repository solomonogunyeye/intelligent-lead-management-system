# LEADLIFT release acceptance report

**Current verdict: NOT ACCEPTED — REMEDIATION OR VERIFICATION INCOMPLETE**

## Source and environment

- Branch: `arena/45cf44a2-intelligent-lead-management-sy`
- Last verified source HEAD: `a9f9ede4c74487186678614c7e9bb7015c81e2e8`; remediation edits remain uncommitted.
- Project minimum: CPython >=3.11.5. Sandbox uses CPython 3.11.2; the available 3.11.18 binary lacks zlib, `_ssl` and `_sqlite3`.
- OS-keyring candidates: Windows Credential Manager, macOS Keychain, Linux Secret Service. None has real lifecycle acceptance evidence yet.
- Playwright is installed in the existing venv; matching Chromium is absent.

## Evidence and gate status

| Gate | Current evidence | Status |
|---|---|---|
| Dependency vulnerability audit | `docs/evidence/pip-audit.json`; declared exact pins audited, including SoupSieve 4.0.0; no known vulnerabilities | Partial: clean resolver/install audit still required |
| Existing-environment regression | 705 tests passed in 60.36s (2026-12-09, CPython 3.11.2) | PASS for this interpreter only |
| Targeted preflight/auth/key/backup/restore/plaintext-migration tests | 62 passed in 4.00s | PASS for test doubles and available local runtime only |
| Runtime and clean install | Minimum-version gate implemented; no complete supported interpreter/install available | BLOCKED |
| Startup preflight | `python run.py preflight` reports blocked runtime/keyring rather than starting app; SQLCipher temporary encrypted round trip passed in this sandbox | Code path tested locally; platform readiness BLOCKED |
| Genuine keyring | Current Linux keyring selects fail backend; no Secret Service service available | BLOCKED |
| Real browser and screenshots | Playwright Chromium executable missing | BLOCKED |
| Operational seven-workflow E2E | No real keyring/browser environment and no controlled live UI session | BLOCKED |
| Final extracted archive | No current verified release archive built | NOT DONE |
| GitHub publication | No commit/push | NOT PUBLISHED |

## Recent architecture changes

- Added ADR 0001 for local single-operator architecture, platform claims, managed runtime requirement, keyring, preflight, loopback binding and independent release evidence.
- Added OS-specific backend-family matching in `leadlift.key_management`: a Windows backend is not accepted on Linux, and vice versa. This validates backend selection, not the actual OS service lifecycle.
- Added `leadlift.preflight` checks for Python, standard-library modules, imports, encrypted SQLCipher create/reopen/integrity, temporary keyring write/read/delete, DB-key state, existing database safety and writable data directory.
- Added `run.py preflight [--browser]`; initialization and launch are gated by preflight. Direct UI launch also gates on preflight except under a pytest harness.
- Launcher defaults to IPv4 loopback; all-interface binding requires explicit `LEADLIFT_SERVER_ADDRESS=0.0.0.0` and prints a warning.
- Added unit tests for preflight, encrypted DB safety, OS backend mapping and listener defaults.

Verification after these edits: 705 tests passed (60.36s, final rerun); focused preflight/launcher/UI tests 15 passed (0.89s; prior focused run); pip check, compilation and diff checks passed. `python run.py preflight` intentionally exits 1 with BLOCKED due CPython 3.11.2 and unavailable real keyring. Declared-pin pip-audit reports no known advisories but lacks clean resolver/install proof.

These changes improve early detection, OS backend matching and safe startup but do not provision a managed Python, establish an OS service, install Chromium, or satisfy release acceptance.

## Remaining acceptance work

Run the clean resolver-backed install and audit on supported CPython, genuine OS keyring lifecycle, clean extracted archive, real browser and operational E2E on authorized platform runners. Do not build or publish the accepted release archive until those gates pass.
