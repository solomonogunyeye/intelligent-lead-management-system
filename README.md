# LEADLIFT

LEADLIFT is a Streamlit customer-inquiry manager for small service businesses. It preserves the existing channel adapters, encrypted SQLCipher persistence, AI-assisted extraction/drafting, inquiry workflows, follow-ups and reporting. This release adds a versioned customer workspace, inquiry-to-customer linking, human-reviewed duplicate search, explicit customer merges, notes, communication templates, reusable inquiry workspaces, configurable follow-up recommendations and recorded-data performance metrics.

## Requirements and setup

- CPython 3.11.5 or newer (the lockfile includes dependencies requiring this minimum)
- A working SQLCipher build (`sqlcipher3` Python package)
- A functioning OS secure keyring backend; Windows Credential Manager, macOS Keychain and Linux Secret Service are integration candidates, but each platform must pass its release verification matrix before being described as supported. The application fails closed if key access is unavailable.

```sh
python -m venv .venv
. .venv/bin/activate              # Windows: .venv\\Scripts\\activate
python -m pip install --upgrade pip
python -m pip install -e . -c requirements-lock.txt
cp .env.example .env              # review non-secret settings only
python run.py preflight          # validate runtime, SQLCipher, filesystem and OS keyring
python run.py create-admin       # prompts securely; stores verifier in OS keyring
python run.py init-db            # initializes encrypted SQLCipher storage
python run.py
# Rotate the administrator password later with: python run.py change-password
```

The launcher binds to loopback (`127.0.0.1`) only. Open http://localhost:8501. Non-loopback binding is not supported; this remains a single-operator local application. Optional adapters require their extras, e.g. `pip install -e '.[browser]'` or `pip install -e '.[gmail]'`. Live URL extraction needs Playwright plus an installed Chromium runtime; local HTML parsing and e-mail extraction do not launch Chromium. Configure integrations only through their documented secure credentials/configuration mechanisms. No communication is automatically sent by template or AI draft functionality. AI processing sends inquiry context to the configured Ollama endpoint; the default is local (`127.0.0.1`). A remote `OLLAMA_HOST` may transmit customer data outside the machine, so configure one only after assessing provider privacy, retention and authorization.

## Current application architecture

- `run.py` starts the Streamlit application and database commands.
- `leadlift/ui.py` provides the user interface and routes existing dashboard, inquiry, follow-up, intake, intelligence, reports and settings workflows.
- `leadlift/adapters/` provides manual, browser, CSV and messaging/social intake integrations.
- `leadlift/ai/` processes inquiry text and validates AI extraction/draft output. Customer content is untrusted; review drafts before use.
- `leadlift/repository.py`, `models.py`, `tasks.py`, and `dashboard.py` implement business/data workflows.
- `leadlift/db.py` initializes encrypted SQLCipher storage and runs schema migrations; `key_management.py` abstracts OS keyring access.
- `leadlift/workspace.py`, `workflows.py`, and `analytics.py` provide customer profiles/links/merges/notes, saved filter configurations, configurable follow-up recommendations, validated status transitions, and timestamp-derived performance metrics.
- `leadlift/ui_pages/customers.py` provides the customer workspace and template management, integrated into the Streamlit navigation.

Intake flows from channel adapters to validated inquiry models, deduplication and encrypted persistence; users review/manage inquiries and tasks; dashboard/reporting aggregates recorded data. Integrations can require external credentials/services and are not all verifiable offline.

## Schema and migration

Schema version 7 includes customer records and inquiry association, notes, templates, saved workspaces, follow-up rules, ordered pipeline stages, configurable allowed transitions and audit actor identity. Existing inquiry data is retained; customer association starts unset and is never inferred or automatically merged. Versioned migrations are transactional. Back up encrypted data before upgrades and validate on a staging copy. Do not copy a live database file as a backup: use the verified SQLCipher online backup workflow.

## Local API (loopback only)

The optional JSON API is started with `python run.py api` and binds only to `127.0.0.1:8765`; its server rejects non-loopback addresses. Provision a read-only token with `python run.py create-api-token`, or a scoped write/import/export token with `python run.py create-api-write-token`. Tokens are displayed once, stored as digests with scope and expiry metadata in the OS keyring, and should be treated as secrets. `python run.py rotate-api-token` replaces the active token (preserving its scopes), and `python run.py revoke-api-token` removes it. The API is a local integration surface, not approved for public, remote, or production deployment.

## Security notes

Encrypted storage is dependent on SQLCipher and a supported OS keyring. Do not weaken this requirement or put database keys in `.env`. Exports may contain sensitive customer information; restrict access and storage. Template and note content is untrusted text. `workspace.merge_customers` requires explicit confirmation and records an audit event. The local UI requires the single provisioned administrator account; Argon2id password verifiers and the database key are stored in the OS keyring. Session state is server-side, idle/absolute expiry is enforced, and every normal database connection checks the live session again. This is a single-operator workspace, not a multi-user/tenant product: the administrator can access all local records, and it does not provide staff roles or record ownership. Run behind a trusted local interface or an authenticated reverse proxy; do not expose directly to an untrusted network. The security audit still lists target-platform keyring and deployment/browser verification gates.

See `docs/ENGINEERING_STATUS.md` for implemented scope, audit limitations and verification status.

## Tests

```sh
python -m pip install -e '.[dev]'
python -m pytest -q
```

The test suite uses explicit context-local fixture injection and a fake keyring; there is no environment-variable authentication bypass. Run the suite with the declared supported Python version. Provision a real OS keyring and validate against a disposable encrypted database before migrating valuable data.

## Project structure

```text
leadlift/       application, adapters, AI, persistence and UI
assets/         project screenshots
 tests/         unit and integration tests
docs/           engineering status and security limitations
```

See `.env.example` for non-secret configuration names. Never package customer databases, credentials, key material or private certificates.
