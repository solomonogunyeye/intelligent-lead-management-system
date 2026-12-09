# Architecture and deployment model

## Deployment model

LEADLIFT is a local single-operator Streamlit workspace. Its one administrator has access to all local customer and inquiry records. It is not a multi-user/tenant server and offers no staff roles or record ownership. The launcher binds to `127.0.0.1` by default. Setting `LEADLIFT_SERVER_ADDRESS=0.0.0.0` is an explicit exposure opt-in for controlled preview/deployment only; it is not a supported substitute for a reviewed authenticated proxy.

Core customer, inquiry, search, pipeline and follow-up workflows are local after installation. URL extraction and configured integrations/AI may require external network access. Drafting/templates do not automatically send messages. Optional integration dependencies must not be required for core startup.

## Components

- `run.py`: command entry point, runtime/environment preflight, encrypted database startup and Streamlit launch.
- `leadlift/preflight.py`: side-effect-limited runtime/module/SQLCipher/keyring/filesystem checks; its keyring probe stores and removes only a randomly named temporary item.
- `leadlift/ui.py`: Streamlit views and navigation, with a startup preflight for direct Streamlit launches too.
- `leadlift/auth.py`: local administrator credentials in the OS keyring, session expiry/revocation and operation authorization.
- `leadlift/key_management.py`: explicit accepted OS keyring backend classes and separate database/backup key names.
- `leadlift/db.py`: SQLCipher database lifecycle, schema migrations, access scopes and encrypted online backup.
- `leadlift/restore.py`: backup validation, staging and confirmed restore.
- `leadlift/adapters/`: intake/import adapters, including optional browser extraction.

## Environment policy

Declared runtime minimum is CPython `>=3.11.5`. The OS-keyring candidates named by current documentation are Windows Credential Manager, macOS Keychain and Linux Secret Service. None is release-verified until it passes the platform matrix: clean runtime/install, genuine key persistence, database/backup/recovery and application E2E. Python portability is not platform acceptance.

Installation and release archive/runtime-manager architecture remains incomplete. See [ADR 0001](adr/0001-deployment-and-verification-architecture.md), [runtime policy](RUNTIME_AND_DEPENDENCY_POLICY.md) and [release acceptance](RELEASE_ACCEPTANCE_REPORT.md).
