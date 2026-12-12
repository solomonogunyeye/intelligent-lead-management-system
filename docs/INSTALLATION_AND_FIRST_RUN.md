# Installation and first run

## Current prerequisites

- CPython 3.11.5 or newer; CPython must have working SSL, zlib and SQLite modules.
- A successful SQLCipher `sqlcipher3` native package install.
- A persistent OS keyring backend accepted by LEADLIFT. Do not use a plaintext or fail backend.
- Optional browser extraction: the project's Playwright extra plus its matching Chromium browser and system libraries.

These are requirements, not a claim that each OS has passed the release matrix. The current sandbox is below the Python minimum and has no genuine OS keyring or Chromium; see `docs/RELEASE_ACCEPTANCE_REPORT.md`.

## Source development setup

From the repository root and using the intended CPython interpreter:

```sh
python -VV
python -c 'import ssl,zlib,sqlite3; print(ssl.OPENSSL_VERSION,zlib.ZLIB_VERSION,sqlite3.sqlite_version)'
python -m venv .venv
. .venv/bin/activate                  # Windows PowerShell: .venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -e . -c requirements-lock.txt
python run.py preflight
python run.py create-admin
python run.py init-db
python run.py
```

The launcher also runs preflight before database initialization. Direct Streamlit startup performs a preflight at UI entry as well. `python run.py preflight --browser` additionally requires that Playwright can launch Chromium. Preflight reports READY, READY WITH OPTIONAL LIMITATIONS, BLOCKED or UNSAFE and avoids displaying key material or raw exception traces.

The launcher listens only on loopback by default. For a controlled hosted preview only, `LEADLIFT_SERVER_ADDRESS=0.0.0.0` explicitly opts into all-interface binding; add a trusted network boundary and do not treat this as multi-user isolation.

## First-run safeguards

`preflight` does not initialize or migrate the application database. It performs disposable SQLCipher and keyring checks and refuses to proceed if an existing database has no key in the OS store. `init-db` is the explicit encrypted database initialization/migration command. A missing key must be recovered from the correct OS keyring or a separately secured recovery process; do not delete the database or replace the key.

Create the administrator only after the secure keyring preflight succeeds. Passwords are prompted interactively and the Argon2id verifier is stored in the OS keyring. Database and backup keys are separate persistent keyring entries. Never set `LEADLIFT_TESTING=1` outside pytest.

## Known installer gap

The commands above describe source development setup. A per-user installer that provisions a complete official Python runtime, verifies the downloaded runtime hash, creates an isolated environment and installs a hash-locked dependency closure has not yet been implemented or accepted. Do not use the current sandbox Python 3.11.2 or the incomplete 3.11.18 build as proof of installation.
