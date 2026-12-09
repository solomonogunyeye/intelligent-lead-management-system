# LEADLIFT source archive manifest

The release ZIP is assembled from the repository source with a single `LEADLIFT/` top-level directory. It includes application Python modules, SQL schema, tests and synthetic test fixtures, documentation, dependency declarations/constraints, sample environment configuration, and screenshots. It excludes Git metadata, virtual environments, build/cache artifacts, local `.env`, logs, runtime database files and secrets.

## Independent setup

Tested Python version: CPython 3.11 on Linux. Setup requires an OS keyring backend that meets LEADLIFT's secure-backend policy. The sandbox's failing/no-keyring backend is intentionally rejected by the app; the pytest-only fake backend is not shipped as runtime configuration.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e . -c requirements-lock.txt
python -m pip install -e '.[browser,gmail]' -c requirements-lock.txt  # optional channels
python run.py init-db
python run.py
```

For browser-driven live URL extraction, install the Playwright Chromium runtime using the approved Playwright installation procedure for your platform. Local HTML parsing does not require Chromium. See `README.md` and `docs/ENGINEERING_STATUS.md` for supported environment limitations and warnings.

## Archive safety and verification

Archive files intentionally do not include LEADLIFT databases, user data or production secrets. `.env.example` has placeholders only. CRC validation and clean extraction are performed for each archive build; `requirements-lock.txt` is a tested Linux/CPython 3.11 constraints snapshot, not a multi-platform wheel lock.
