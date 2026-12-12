# LEADLIFT complete application audit

**Assessment date:** 2026-12-09 UTC.
**Initial audit scope:** static repository review and historical evidence reconciliation, before the follow-up remediation run. The follow-up created an isolated local `.venv` and executed tests on unsupported CPython 3.11.2 (721 passed); no Windows owner checkout or Brave/browser session was available. See `docs/evidence/FINAL_REMEDIATION_ACCEPTANCE_2026-12-09.md` for the complete later evidence and blockers.
**Local checkout:** `the repository root`; HEAD `eb72e5d50beb6714455b8351e8490af8af953b1b`.
**Published remote branch observed read-only:** `origin/arena/45cf44a2-intelligent-lead-management-sy` at `6fda149719e4f61c3c5608822d98e2db65ae5821`.

## Executive result

LEADLIFT has materially more than a placeholder UI: it contains an inquiry workflow, multiple intake adapters, SQLCipher persistence, AI extraction/drafting, follow-up tasks, search, customer profiles, saved views, pipeline configuration, exports, backups and restore. The follow-up remediation environment enabled a full test run: 721 passed, 0 failed, 0 skipped on CPython 3.11.2. That interpreter is below the declared >=3.11.5 minimum, and the configured lock could not be installed as written. The Windows checkout remains inaccessible, so this does not establish the owner's installation as operational.

The software is a browser-served Streamlit web application configured for local single-administrator use. **LEADLIFT is not accepted for public production use.** The environment-authentication bypass and authentication/keyring backend mismatch were remediated in local source with automated tests. Historical audit coverage, supported-runtime dependency resolution, key lifecycle, Windows, live browser extraction/visual QA and the Brave crash remain incomplete or blocked. See the final remediation acceptance report for current results.

## 1. Boundary and repository state

The Windows owner path `$env:USERPROFILE\LEADLIFT` was not accessible. No claim is made that this audit inspected or changed that checkout. User-reported Windows environment facts are recorded separately as owner-reported and not independently verified.

Bootstrap/instructions review: no repository `AGENTS.md`, bootstrap file, or contributor instruction file was found. GitHub issue list for this repository returned `[]`. No approved engineering skills catalog is available in the inspected checkout/session.

Current worktree at audit start has 18 modified tracked files and 60 untracked files, with no staged changes and no deleted/renamed paths reported. No ignored items were returned by `git status --ignored --short`. Files are fully enumerated in `docs/FINAL_ACCEPTANCE_AND_REMAINING_WORK.md`. The extensive changes are preserved; none was reverted or staged. The local branch is not checked out at the previously published commit: it is at `eb72e5d`, whereas the fetched remote feature branch is `6fda149`. The working tree contains an overlay of later source and documents. Do not treat current files as a clean checkout of `6fda149`.

## 2. Architecture and dependencies inspected

- Entrypoints: `run.py`, Streamlit UI `leadlift/ui.py`, local Windows wrappers under `scripts/`.
- Domain/data: `leadlift/models.py`, `repository.py`, `db.py`, `schema.sql`, `status.py`, `tasks.py`, `pipeline.py`, `workflows.py`, `workspace.py`, `search.py`, `analytics.py`, `dashboard.py`.
- Security: `auth.py`, `key_management.py`, `preflight.py`, `restore.py`, `recovery_bundle.py`, `logging_config.py`.
- Integrations: adapters for manual, browser, CSV, Gmail/email, website form, WhatsApp, Facebook, Instagram and Telegram; AI provider/Ollama processing.
- Config/dependencies: `config.py`, `pyproject.toml`, `requirements-lock.txt`, `.env.example`.

The application is browser-facing and server-rendered by Streamlit. The server currently uses a local file database and process-local state/locks. It is not implemented as an API plus separately deployable SPA. The only provisioned identity is a single workspace administrator; no individual staff users or tenant boundaries exist.

## 3. Business workflow inventory

| Workflow | Code evidence | Tests in tree / status |
|---|---|---|
| Inquiry intake/create | Adapters map channel payloads into inquiry models; repository save/deduplicate; manual intake UI. | Adapter suites for email, social/webhook, browser and persistence. Current run blocked; historical suite claims only. |
| Inquiry read/list/search/filter | `InquiryRepository.get_all/search/search_and_filter`; unified search module and UI. | `test_search.py`, `test_search_filter_export.py`, UI tests. Not executed in this environment. |
| Inquiry update/status/delete | Repository update/delete and status manager; pipeline transition workflow checks allowed edges, active stage, contact fields, transaction, history/audit. | Integrity, workflow, pipeline and UI tests exist. Not executed now. |
| Customer workspace | Create/profile, link inquiry, notes, human-reviewed duplicate candidates, explicit merge, customer CSV preview/commit. No automatic identity merge. | Workspace/customer import/UI tests exist. Not executed now. |
| Assignment/ownership | Follow-up task has optional `assigned_to`; current product principal is one administrator. No staff directory or record owner authorization. | No test establishes multi-user assignment/authorization; functionality not provided. |
| Follow-up | Task CRUD/completion, due-date/rule recommendations, explicit materialization; no automatic outbound notification. | Workflow/dashboard/workspace tests exist. Not executed now. |
| Templates and drafts | Template CRUD/rendering and response drafts; no automatic send. AI drafts require human review per README. | UI/AI tests exist. Not executed now. |
| Import/export | CSV preview before commit, bounded customer imports, inquiry export, CSV formula sanitization. Exports can contain sensitive data. | CSV import/export and search/filter export tests exist. Not executed now. |
| Dashboard/metrics | Counts, charts and timestamp-derived conversion/response metrics. | Dashboard/analytics tests exist; denominators/data semantics need live dataset validation. |
| Integrations/AI | Gmail and channel adapters plus local-default Ollama provider. Remote endpoint can transmit inquiry context, documented in README. | Mock/unit adapter/AI tests exist; actual providers, credentials, remote privacy, external systems and network failures are not proven. |
| Backup/restore | SQLCipher online backup, separate backup key, inspect, staged restore and rollback copy; process lock only. | Backup/restore tests exist. No Windows owner backup/restore result supplied. |

**Data quality caveats:** Some UI functions are present only in local files not tracked by current HEAD because the checkout/remote diverged; the current branch overlay itself is the working code. A source method does not prove its UI wiring, restart durability or authorization; these remain unverified without executing the app. No user assignment system exists beyond optional task text.

## 4. Reliability and error handling review

Implemented safeguards visible in source include parameterized SQL for dynamic user values, bounded CSV parsing, transaction-wrapped pipeline/customer import operations, explicit status validation, deduplication constraints, temporary SQLCipher migration staging, backup integrity checks and restore rollback copy. UI and adapters have tests for various failure cases.

Unresolved or unverified:

- Windows runtime launch, browser login, DB init/migrate, reopen and error paths not observed.
- No full test execution in this audit; no project `.venv` exists here and system Python lacks pytest/dependencies.
- Startup preflight is code, not proof of environment readiness. User-reported setup did not initialize the app DB.
- SQLite and restore locks are process-local. Concurrent independent application processes are not coordinated; docs instruct stopping other processes for restore.
- No current real-browser behavior, crash dump, Windows event data, performance/load run, memory profiling or sustained-operation test.
- Some boundaries still return/record exception-derived messages; inspect each interface to ensure local paths and customer content are not surfaced. No comprehensive error-leakage dynamic test was possible.

## 5. Sign-in and Brave

The current checkout contains a Streamlit sign-in form and the current uncommitted redesign includes username/password fields, visibility checkbox, spinner and generic error. The authentication flow runs in the Python Streamlit process and uses Streamlit session state; there is no dedicated login HTTP API or React client. AppTest coverage in the tree checks render, invalid result, backend exception/malformed return and toggle. The prior agent reported a 709-test full suite, but that is prior-turn evidence, not rerun here.

The owner-reported whole-Brave process exit remains **unresolved**. No Brave binary/version, Windows event, Reliability Monitor data, PowerShell output from the owner, browser console trace, GPU record or crash report was available. It is therefore not possible to classify cause as app, Streamlit, Chromium/Brave, GPU/driver, dependency or external environment. Do not claim the redesign fixes a whole-process crash. Use the safe procedure in `docs/BRAVE_SIGNIN_TROUBLESHOOTING.md`.

## 6. Cross-reference

- Historical IDs and counts: `docs/MASTER_HISTORICAL_DEFECT_REGISTER.md`.
- Security and protection review: `docs/SECURITY_AND_DATA_PROTECTION_AUDIT.md`.
- Owner environment evidence: `docs/WINDOWS_OWNER_VERIFICATION_REPORT.md`.
- Hosting/product limitations: `docs/WEB_APPLICATION_ARCHITECTURE_AND_DEPLOYMENT_READINESS.md`.
- Decision and staged plan: `docs/FINAL_ACCEPTANCE_AND_REMAINING_WORK.md`.

## Follow-on implementation addendum — 2026-12-09

The assessment above records the audit state before the current follow-on UI/API work. Subsequent local source now includes a restrained application-wide Streamlit theme, shared screen headers and control styling, and an optional loopback-only scoped JSON API with keyring-only token verifiers, expiry, rotation/revocation, request-scoped identity, write/read DB-operation guards, rate limits, request bounds, auditing and regression tests. Current API details are in `docs/API.md`; security controls and limits are in `docs/SECURITY_AND_DATA_PROTECTION_AUDIT.md`.

This addendum does not change the original evidence date/results or constitute acceptance. In the current continuation environment the Python 3.11.2 system interpreter lacks pytest and project dependencies; the newly added tests therefore remain unexecuted. The browser visual audit is still pending and public/remote API deployment remains unsupported.
