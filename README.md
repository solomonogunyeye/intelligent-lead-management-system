# LEADLIFT

LEADLIFT is a Streamlit customer-inquiry manager for small service businesses. It preserves the existing channel adapters, encrypted SQLCipher persistence, AI-assisted extraction/drafting, inquiry workflows, follow-ups and reporting. This release adds a versioned customer workspace, inquiry-to-customer linking, human-reviewed duplicate search, explicit customer merges, notes, communication templates, reusable inquiry workspaces, configurable follow-up recommendations and recorded-data performance metrics.

## Requirements and setup

- Python 3.10+
- A working SQLCipher build (`sqlcipher3` Python package)
- A functioning OS secure keyring backend (Windows Credential Manager, macOS Keychain, or Linux Secret Service); the application must fail closed if key access is unavailable.

```sh
python -m venv .venv
. .venv/bin/activate              # Windows: .venv\\Scripts\\activate
python -m pip install --upgrade pip
python -m pip install -e . -c requirements-lock.txt
cp .env.example .env              # review settings; never put secrets in source control
python run.py init-db
python run.py
```

Open http://localhost:8501. Optional adapters require their extras, e.g. `pip install -e '.[browser]'` or `pip install -e '.[gmail]'`. Live URL extraction needs Playwright plus an installed Chromium runtime; local HTML parsing and e-mail extraction do not launch Chromium. Configure integrations only through their documented secure credentials/configuration mechanisms. No communication is automatically sent by template or AI draft functionality. AI processing sends inquiry context to the configured Ollama endpoint; the default is local (`127.0.0.1`). A remote `OLLAMA_HOST` may transmit customer data outside the machine, so configure one only after assessing provider privacy, retention and authorization.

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

Schema version 5 adds customer records, inquiry-to-customer association, notes, templates, saved-view storage, follow-up-rule configuration and audit events. Existing inquiry data is retained; the association starts unset and must not be inferred or merged automatically. Database migration code is in `leadlift/db.py`. Back up the encrypted database using the existing recovery procedures before upgrades. Do not copy the live database file as a backup: SQLCipher/WAL consistency and key lifecycle must be considered. The new schema tables are a foundation; not all requested administration and lifecycle screens are implemented in this release.

## Security notes

Encrypted storage is dependent on SQLCipher and a supported OS keyring. Do not weaken this requirement or put database keys in `.env`. Exports may contain sensitive customer information; restrict access and storage. Template and note content is untrusted text. `workspace.merge_customers` requires explicit confirmation and records an audit event. This is a locally operated single-workspace application; source inspection does not establish a multi-user authorization model. Do not expose it to an untrusted network without adding and independently testing authentication, authorization, CSRF/session, and deployment controls. No claim of complete security is made.

See `docs/ENGINEERING_STATUS.md` for implemented scope, audit limitations and verification status.

## Tests

```sh
python -m pip install -e '.[dev]'
python -m pytest -q
```

The repository's baseline suite could not be run in the implementation environment because pytest was not installed. Run the commands above in a provisioned environment before deployment. Start with `python run.py init-db` and validate the application against a disposable encrypted database before migrating valuable data.

## Project structure

```text
leadlift/       application, adapters, AI, persistence and UI
assets/         project screenshots
 tests/         unit and integration tests
docs/           engineering status and security limitations
```

See `.env.example` for non-secret configuration names. Never package customer databases, credentials, key material or private certificates.
