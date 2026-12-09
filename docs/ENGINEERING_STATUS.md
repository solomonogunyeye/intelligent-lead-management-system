# Engineering status and security assessment

## Scope and evidence

Repository inspected: Python 3.10+; Streamlit UI; SQLCipher-backed SQLite persistence; keyring-backed key abstraction; modular channel adapters; optional AI/provider integration; pytest suite. Entry points and core modules: `run.py`, `leadlift/ui.py`, `db.py`, `key_management.py`, `repository.py`, `models.py`, `tasks.py`, `dashboard.py`, `ai/`, and `adapters/`. Existing baseline test execution was attempted with both `pytest -q` and `python -m pytest -q`; both were blocked because pytest is absent (`No module named pytest`). No claim of passing tests is made.

## Implementation register

| Capability | Delivered in this change | Known gap |
|---|---|---|
| Customer workspace | Version 5 schema; customer screen; inquiry linking; profile includes inquiries, status history, follow-ups and notes; duplicate candidates; confirmation-gated merge with audit | No per-user ACL; does not automatically infer associations |
| Follow-up | Configurable status/delay rules; transparent recommendation queue; explicit materialization to tasks; current overdue/upcoming task workflow retained | No external notifications, escalation assignment policy or response performance dashboard |
| Templates/response | Template management, bounded placeholders, draft-only text, existing AI draft workflow retained | No delivery provider; templates are not automatically sent |
| Search/workspaces | Existing inquiry query/filter; saved filters and workspace selection integrated | Search does not yet span all notes/customer records; no multi-user view ownership |
| Pipeline | Existing status graph and status history retained; transition service validates graph and contact data on key stages | Stage configuration and visual pipeline board not added |
| Insights | Date-range counts, source distribution, conversion rate, mean response/resolution intervals computed from history, overdue task count | No channel effectiveness causal analysis or workload assignment metric; metrics omit absent history |
| Data centre | Existing recovery/export mechanisms retained; no unsafe live DB copying introduced | No complete import/restore admin centre or new export authorization; deployment remains single-user/local-context |

## Security findings register

This is a source-review status register, not a full penetration test. The source shows SQLCipher key initialization and OS keyring integration; the change does not replace them. Values in new SQL operations are parameterized; merge is transactional, confirmation-gated and auditable. Templates substitute plain text and are not automatically sent. No new external AI transmission or file upload code was added.

| Severity | Evidence / exposure | Remediation or disposition |
|---|---|---|
| High — unresolved | Current architecture is a Streamlit local/single-workspace application; repository does not establish centralized multi-user identity or record-level authorization. Network exposure could allow unauthorized access depending on deployment. | Documented as a deployment blocker for untrusted network use; no incompatible auth subsystem invented. Bind/restrict deployment to trusted local environment pending proper authZ design. |
| Medium — unresolved | Database plaintext-upgrade migration and backup/recovery lifecycle are security-critical and cannot be fully demonstrated without SQLCipher/keyring runtime and fixture tests. | Existing behavior preserved; run lifecycle tests on supported OS backends before production migration. |
| Medium — unresolved | Existing UI uses Streamlit markdown/HTML rendering and exports; comprehensive rendered XSS/CSRF/CSP and browser-origin review was not possible without runtime/browser testing. | No claim of visual/security verification; restrict access and review each untrusted render path before network deployment. |
| Medium — remediated in inspected UI paths | Inquiry/customer/message/AI-derived strings were passed to Streamlit Markdown-capable `st.write`/caption calls in workflow details and intake previews. | Changed customer-controlled outputs to `st.text`, text areas, or dataframes; static XSS rendering tests and AppTest screens pass. Static style HTML remains constant application-owned CSS. |
| Low — addressed in changed feature | Merge ambiguity may combine unrelated identities; saved view/template input can be oversized or malformed. | No automatic merge; explicit confirmation, validation bounds, parameterized queries, transaction and audit record. |
| Not established | SQL injection in changed workspace APIs | Query parameters used for all user values. Dynamic SQL identifiers are absent in this module. Runtime adversarial DB test remains pending. |

The full pytest suite ran after installing the declared development and optional browser/Gmail dependencies: **665 passed**. The two initially failing cleanup tests exposed a contradiction in their assertions: they asked cleanup to remove the temporary root while expecting a regular target inside that root to remain. They now assert fail-closed behavior when a symlink points outside the owned root. New customer, workflow, analytics, migration rollback, encrypted backup and Streamlit AppTest coverage passes. Existing defects corrected during verification include the missing `list_backups()` return, launcher ignoring `init-db`/help arguments, machine-specific test paths, and local HTML extraction unnecessarily requiring a Chromium executable; the Browser adapter now starts Chromium lazily for live URL navigation with JavaScript disabled. Gmail extraction's coroutine lifecycle was corrected. Local HTML/browser-adapter logic and Gmail extraction pass without launching Chromium; live URL navigation and real browser visual tests remain unverified. Previously observed unawaited-coroutine warnings were addressed by running the local async extraction on a worker loop when called from an active event loop.

A test-only ephemeral fake keyring backend was added to `tests/conftest.py`; it is never used in production and production key retrieval still fails closed. No OS-backed key lifecycle integration could be exercised in this sandbox. No dependency vulnerability scanner or visual browser was available; no full third-party supply-chain scan was run. ### Findings detail and verification

- **High / unresolved — network deployment has no user identity/record authorization.** Affected: `run.py`, `leadlift/ui.py`, all data services. Scenario: if an operator exposes the Streamlit listener on an untrusted LAN or internet, an unauthenticated visitor may be able to view or alter the local business workspace. Exploitability depends on deployment; there is no in-app authorization gate. Remediation: not addressed by a new incompatible authentication layer; `run.py` remains a local-only launcher and README/docs warn against network exposure. Verification: AppTest verifies functional screens, not network access-control. Block production exposure until authentication/session protection and per-record authorization are designed and tested.
- **Medium / unresolved verification limitation — real OS keyring lifecycle.** Affected: `leadlift/key_management.py`, `leadlift/db.py`. The app rejects insecure backend types and unavailable key retrieval, and database tests use a test-only fake backend. No supported Windows Credential Manager/macOS Keychain/Linux Secret Service was available for real key generation, persistence, rotation/recovery or failover lifecycle tests. Verification: `tests/test_key_management.py` and SQLCipher migration/backup tests pass with a test-only backend; no plaintext fallback was added.
- **Medium / remediated — markdown-capable display of customer-controlled content.** Affected: `leadlift/ui.py` inquiry/detail, AI queue, browser intake and channel preview paths; `leadlift/ui_pages/customers.py`. Scenario: crafted names, inquiry text, AI output or warnings could be interpreted as Markdown in display contexts. Remediation: those values are rendered with `st.text`, text areas, or dataframes; raw templates remain plain text. Verification: `tests/test_ui_rendering.py` (17 tests) and `tests/test_workspace_ui.py` pass. This is not a complete audit of Streamlit's internal browser security behavior.
- **Low / addressed — data migration interruption.** A crash/failing DDL statement during a multi-step migration could leave partial v5 schema. Remediation: explicit transaction with rollback; no implicit `executescript` commit. Verification: v1–v4 migration tests plus injected v5 migration failure rollback test pass.
- **Low / addressed in existing code and preserved — CSV formula injection.** A customer name beginning with spreadsheet formula characters could execute a formula when an exported CSV is opened in spreadsheet software. Remediation: `_sanitize_csv_value` neutralizes dangerous leading characters; existing export tests verify it.
- **Low / addressed in test-only safety contract — path cleanup symlink escape.** Symlink traversal could remove data outside a test-owned temp directory. Cleanup rejects paths resolving outside the temp root; adversarial tests now verify refusal and preserve the external target.

MFA, password-reset, account enumeration, browser CSRF/CSP/cookie/header hardening and record ownership controls are **not applicable to an implemented login system because no login system exists**; their absence is not evidence that network use is safe. Dependency vulnerability scanning and a complete adversarial review of every adapter/provider were not run. No full severity count or complete vulnerability-free claim is made. No Critical issue was established by this limited audit; the unresolved High deployment blocker prevents full acceptance.

## Migration

`SCHEMA_VERSION` is incremented from 4 to 5. Migration creates customer, notes, template, saved-view, follow-up-rule and audit tables, then adds nullable `inquiries.customer_id`. No old record is merged or assigned. Migrations now use `BEGIN IMMEDIATE` with rollback on failure (no `executescript` implicit commit); a v5 failure-injection test verifies rollback. Existing v1–v4 upgrade tests and SQLCipher-backed tests pass. Still validate against a separately retained populated v4 database in staging before production.

## UI, accessibility and visual verification

Existing Streamlit interface and navigation were preserved to avoid replacing functional workflows. This change does not constitute a complete UI redesign. Browser-based rendering, desktop/mobile screenshots, keyboard testing and audit against all 20 anti-slop rules were not performed; thus no rule is certified visually verified.

## Skills and tools

No separate skills catalog or browser visual-testing environment was exposed in the workspace. The anti-slop constraints were read from the task but a complete redesign was not undertaken. `pytest` and browser test execution were unavailable. No external skill installer was run.

## Acceptance limitations

All seven requested product capabilities are not complete to the requested acceptance bar. This change is a scoped additive foundation, not a finished major expansion. Install development dependencies, run baseline and new migration/security tests, perform browser verification, complete the outstanding feature screens and validate recovery lifecycle before production use.
