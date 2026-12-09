# LEADLIFT engineering and verification status

## Supported deployment profile

- CPython 3.11.5+ per `pyproject.toml`; compatible patch-level runtime verification is blocked here. Sandbox interpreter is 3.11.2.
- Streamlit, SQLCipher, OS keyring; local single-operator deployment. One administrator has full access to all local data. Staff roles, record ownership/tenant isolation and multi-user service deployment are not supported.
- Start from the repository root. Provision the local administrator with `python run.py create-admin`, initialize encrypted storage with `python run.py init-db`, then launch `python run.py`. If keyring/SQLCipher unavailable, startup must fail closed. Keep listener local or put behind a separately verified authenticated reverse proxy.

## Current implementation

| Workflow | Implementation | Evidence / caveat |
|---|---|---|
| Customer workspace | Customer profile, inquiry links, notes, candidate duplicates, confirmation-gated merge and audit, CSV import/export | Backend tests pass; no multi-user ownership |
| Follow-up | Tasks, status/delay rules, recommendation queue, explicit materialization, CSV export | No outbound notifications or automatic delivery |
| Templates/drafts | Communication templates and saved drafts | Draft-only; no automatic external sending |
| Search | Cross-entity parameterized search, filters, bounded pagination, saved workspaces | Search tests pass; admin can search all workspace data |
| Pipeline | Ordered stages, active flags, allowed canonical transitions, history and audit | Pipeline tests pass; all canonical statuses remain represented |
| Intelligence | Existing AI extract/classify/draft flows; prompt separates customer content from system instructions | Provider may transmit data to configured Ollama endpoint; local default recommended |
| Data/recovery | Validated inquiry/customer import, exports, SQLCipher online backup, inspect and confirmed restore | Restore is process-local coordinated; stop other application processes first |

## Authentication and authorization

`leadlift.auth` now provides one local administrator provisioned explicitly by CLI, Argon2id password verifier in the OS keyring, server-side session identifier, 30-minute idle and 8-hour absolute expiry, failed-login throttling, logout, and session invalidation when the stored password verifier changes. `leadlift.ui.main` gates the workspace behind sign-in. The public `get_db` and `get_connection` boundaries require a live authenticated principal; sensitive backup/restore functions enforce an explicit permission operation. Audit events receive actor identity through a SQLite trigger/UDF; events created during initialization/migration use `system`.

The model is intentionally single-user: the only principal is workspace administrator and is authorized for any record in the local workspace. No staff roles or per-record owner scopes exist. The `LEADLIFT_TESTING=1` override exists only in pytest fixtures and must never be set for a deployed service. Direct private low-level SQLCipher helpers are internal implementation details, not a supported service API. Browser/proxy behavior and network security are not established by unit tests.

## Encryption and key handling

Database key retrieval accepts explicit OS keyring backend module/class pairs only and checks for 32-byte hex key material. No plaintext fallback exists. A previous dangerous legacy-migration branch treated every SQLCipher open failure as plaintext. It now requires the SQLite plaintext file signature, checks integrity, secures file permissions, stages and verifies an encrypted copy, refuses to overwrite a pre-existing plaintext backup, and rolls back the rename on failure. Tests cover wrong-key preservation and legacy migration.

Real Windows Credential Manager, macOS Keychain and Linux Secret Service were not exercised in this sandbox. Linux runtime has no DBus session/Secret Service daemon; key retrieval correctly fails closed. No real OS backend, key recovery/rotation drill, or multi-process restore lock is claimed verified. Back up using encrypted online backup and separately preserve the approved recovery material; never copy live DB/WAL files by hand.

## Browser intake

Local HTML parsing is non-executing and capped at 2 MiB. URL policy rejects credentials, private/special IPs, local/internal hostnames and non-standard ports; DNS failures and non-public resolutions fail closed. Playwright context disables JavaScript, downloads and service workers; route handler permits GET top-level documents only, revalidates each redirect and blocks subresources. This reduces request surface but does not replace OS/container egress isolation against DNS rebinding. Real Chromium workflow is blocked because no browser binary exists and the Playwright CDN is unreachable from this sandbox. No live extraction/provider workflow is claimed passed.

## Dependency state

The constraints lock has exact pins and is intended for Python >=3.11.5. SoupSieve is pinned to 4.0.0 to address the CVE-2026-126190 finding not fixed by 3.0.2. `pip-audit --no-deps --disable-pip -r requirements-lock.txt` audited 92 exact-pinned packages and reported no known vulnerabilities on 2026-12-09. `--no-deps` is used because this file is a complete transitive pin set; hashes are not present. The sandbox runtime is Python 3.11.2 and cannot install dependencies requiring >=3.11.5; pip resolution and full suite under the declared supported runtime remain blocked. Machine-readable report: `docs/evidence/pip-audit.json`.

## Runtime and visual verification

`leadlift.theme` is tracked, included in the existing source ZIP and imports in the repository environment. The earlier ModuleNotFoundError originated from a preview process launched before `theme.py` was created; it was a stale running process, not a missing committed module. A fresh `AppTest` of `leadlift/ui.py` reaches the unauthenticated sign-in screen, applies the theme and raises no exception. The Streamlit HTTP health/root endpoints return 200, but those checks do not establish database access.

No Chromium screenshot/browser-driven screen audit completed. Source-level styling was simplified (no gradient, negative tracking, decorative metric cards, or icon labels), but desktop/mobile rendering, contrast and workflow interactions remain BLOCKED. `docs/ANTI_SLOP_VISUAL_AUDIT.md` records statuses; no visual criterion is marked fully verified.

## Test evidence in this remediation

Full suite after auth, schema v7, safe database migration, UI theme, browser security hardening, workflow navigation and startup preflight: **705 passed, 0 failed, 0 skipped** (60.36 seconds) under CPython 3.11.2. Compile check and `pip check` pass. Declared-pin pip-audit reports no known CVEs but is not a resolver-backed clean install audit. No tests are intentionally skipped. Real OS-keyring, compatible-Python install and Chromium/live-browser integration are blocked, not skipped or passed. Clean-extraction full-suite test is still pending.

## Release decision

**NOT ACCEPTED — remediation/verification incomplete.** Mandatory blockers remain: target OS keyring verification, declared runtime clean install and test, real-browser extraction/visual inspection, and complete service-level per-record policy verification. Keep the deployment local-only until these gates pass. This document is not a production-readiness claim.
