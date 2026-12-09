# Engineering status and security assessment

## Scope and evidence

Repository inspected: Python 3.10+; Streamlit UI; SQLCipher-backed SQLite persistence; keyring-backed key abstraction; modular channel adapters; optional AI/provider integration; pytest suite. Entry points and core modules: `run.py`, `leadlift/ui.py`, `db.py`, `key_management.py`, `repository.py`, `models.py`, `tasks.py`, `dashboard.py`, `ai/`, and `adapters/`. Existing baseline test execution was attempted with both `pytest -q` and `python -m pytest -q`; both were blocked because pytest is absent (`No module named pytest`). No claim of passing tests is made.

## Implementation register

| Capability | Delivered in this change | Known gap |
|---|---|---|
| Customer workspace | Version 5 schema; customers linked to inquiries; profile aggregation includes inquiry/task/status history; notes; possible-match search; explicit transactional merge with audit record | No fully designed customer screen; legacy inquiries are not automatically linked; no per-user ACL exists |
| Follow-up | Existing task workflow retained; schema supports configurable status/delay rules | Rule evaluation, assignment/escalation analytics and settings workflow not completed |
| Templates/response | Persisted templates and safe bounded placeholder substitution; existing AI drafting remains separate and requires user review | No template management screen or delivery integration; messages are drafts only |
| Search/workspaces | Existing inquiry filtering retained; bounded saved filter configuration API | Unified cross-entity index, ownership-aware views, pagination/UI not completed |
| Pipeline | Existing statuses/status history retained | Configurable pipeline and transition policy UI not completed |
| Insights | Existing recorded-data dashboard retained | New period comparisons, response-time/source effectiveness and exports not completed; no fabricated metrics added |
| Data centre | Existing recovery/export mechanisms retained | No new verified encrypted backup/restore centre or import preview UI delivered |

## Security findings register

This is a source-review status register, not a full penetration test. The source shows SQLCipher key initialization and OS keyring integration; the change does not replace them. Values in new SQL operations are parameterized; merge is transactional, confirmation-gated and auditable. Templates substitute plain text and are not automatically sent. No new external AI transmission or file upload code was added.

| Severity | Evidence / exposure | Remediation or disposition |
|---|---|---|
| High — unresolved | Current architecture is a Streamlit local/single-workspace application; repository does not establish centralized multi-user identity or record-level authorization. Network exposure could allow unauthorized access depending on deployment. | Documented as a deployment blocker for untrusted network use; no incompatible auth subsystem invented. Bind/restrict deployment to trusted local environment pending proper authZ design. |
| Medium — unresolved | Database plaintext-upgrade migration and backup/recovery lifecycle are security-critical and cannot be fully demonstrated without SQLCipher/keyring runtime and fixture tests. | Existing behavior preserved; run lifecycle tests on supported OS backends before production migration. |
| Medium — unresolved | Existing UI uses Streamlit markdown/HTML rendering and exports; comprehensive rendered XSS/CSRF/CSP and browser-origin review was not possible without runtime/browser testing. | No claim of visual/security verification; restrict access and review each untrusted render path before network deployment. |
| Low — addressed in changed feature | Merge ambiguity may combine unrelated identities; saved view/template input can be oversized or malformed. | No automatic merge; explicit confirmation, validation bounds, parameterized queries, transaction and audit record. |
| Not established | SQL injection in changed workspace APIs | Query parameters used for all user values. Dynamic SQL identifiers are absent in this module. Runtime adversarial DB test remains pending. |

No secret scan, dependency vulnerability scan, browser test, SQLCipher migration test or security test suite was available/run. No severity distribution can be presented as a comprehensive audit count. No known Critical issue was established by this limited review; High/Medium limitations remain and block claims of acceptance.

## Migration

`SCHEMA_VERSION` is incremented from 4 to 5. Migration creates customer, notes, template, saved-view, follow-up-rule and audit tables, then adds nullable `inquiries.customer_id`. No old record is merged or assigned. Migration rollback/recovery has not been exercised on a copy of a populated v4 encrypted database; backup first and validate in staging.

## UI, accessibility and visual verification

Existing Streamlit interface and navigation were preserved to avoid replacing functional workflows. This change does not constitute a complete UI redesign. Browser-based rendering, desktop/mobile screenshots, keyboard testing and audit against all 20 anti-slop rules were not performed; thus no rule is certified visually verified.

## Skills and tools

No separate skills catalog or browser visual-testing environment was exposed in the workspace. The anti-slop constraints were read from the task but a complete redesign was not undertaken. `pytest` and browser test execution were unavailable. No external skill installer was run.

## Acceptance limitations

All seven requested product capabilities are not complete to the requested acceptance bar. This change is a scoped additive foundation, not a finished major expansion. Install development dependencies, run baseline and new migration/security tests, perform browser verification, complete the outstanding feature screens and validate recovery lifecycle before production use.
