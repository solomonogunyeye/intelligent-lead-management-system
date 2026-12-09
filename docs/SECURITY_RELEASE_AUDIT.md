# Security and release verification report (work-in-progress)

Date: 2026-12-09 (UTC). Branch: `arena/45cf44a2-intelligent-lead-management-sy`.

## Evidence
- Full automated suite on current working tree: **672 passed** (57.57 seconds), after schema v6, search, import preview, pipeline configuration, backup restore, and test-keyring changes.
- Python compile check: `python -m compileall -q leadlift tests` passed.
- Focused restore + backup tests: 26 passed.
- Focused pipeline and workflow tests: 45 passed.
- SQLCipher FTS5 availability checked in an in-memory connection.
- Initial `pip-audit -r requirements-lock.txt` against the installed lock reported three CVEs in `soupsieve==2.10` (CVE-2026-126190, CVE-2026-126193, CVE-2026-126191). The dependency was updated to the fixed `soupsieve==3.0.2` and project minimum Python was raised to 3.11.5. This sandbox is Python 3.11.2; pip-audit cannot install/resolve that lock here (`3.0.2 Requires-Python >=3.11.5`), so the patched lock is not independently audited in a compatible interpreter. Treat the dependency gate as pending until a clean Python >=3.11.5 environment runs pip-audit and tests.
- App HTTP health endpoint responds 200, but that is not proof of usable app startup: the current OS has no keyring DBus Secret Service daemon/runtime and application initialization fails closed on key retrieval.

## Implemented in this working tree
- Search service uses parameterized queries, bounded result pagination and type/status/priority/date/assignee filters.
- Schema v6 adds pipeline stage ordering, active flags and configurable canonical transition edges.
- Workflow transitions enforce stage availability/configured edges, status rules, optimistic update and audit history.
- Inquiry and customer CSV flows show a preview before commit; customer CSV rejects malformed/duplicate contacts without auto-merge.
- Online encrypted SQLCipher backup verification, staged restore, integrity/foreign key checks, rollback copy and explicit confirmation.
- OS keyring acceptance tightened to explicit supported backend class/module pairs; key material validated as 32-byte hex.
- Central import/export, follow-up recommendation/materialization, customer export and theme design system added/expanded.

## Not verified / gates still open
- No per-user login or operation-boundary actor/record authorization has been delivered; the app remains a single local workspace. Pipeline label “single-operator” is a deployment constraint, not a user-authentication mechanism. Do not expose the app to untrusted network users.
- The current sandbox cannot prove persistent OS-backed key storage because no desktop Secret Service service is present. Windows Credential Manager and macOS Keychain have not been run on their target OSes.
- Restore requires all other LEADLIFT processes to be stopped; code uses process-local coordination. A multi-process deployment needs an OS-level lock/maintenance barrier and a target-platform restore drill.
- Browser extraction/external live source integration has not been exercised end-to-end.
- Playwright Python package exists but Chromium is not installed. Visual redesign source is present; the 20-rule matrix in `ANTI_SLOP_VISUAL_AUDIT.md` remains pending actual screenshots and inspection.
- Fresh isolated install/startup from a clean extracted release has not been verified; current Python is below the proposed fixed dependency's runtime requirement and keyring absence blocks runtime startup.
- GitHub push, independent remote ref/tree verification, final archive/hash, and dedicated-project registration are not completed yet.

## Release recommendation
Do not label this a fully accepted secure production release until each open gate has either been closed with evidence or explicitly accepted as a documented limitation by the owner. Keep work on the existing branch; do not publish secrets or customer data.
