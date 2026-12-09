# LEADLIFT source archive manifest

The release ZIP is assembled from the repository source with a single `LEADLIFT/` top-level directory. It includes application Python modules, SQL schema, tests and synthetic test fixtures, documentation, dependency declarations/constraints and sample environment configuration. The historic `assets/screenshots/screenshot.png` is retained in Git but excluded from the final release archive because it predates the current interface and is not valid visual evidence. The archive excludes Git metadata, virtual environments, build/cache artifacts, local `.env`, logs, runtime database files, customer records, credentials and secrets.

## Independent setup

Declared minimum: CPython 3.11.5. A compatible CPython >=3.11.5 clean install was not available in the sandbox (CPython 3.11.2); do not treat the current environment as runtime verification. Setup requires an OS keyring backend that meets LEADLIFT's secure-backend policy. The sandbox's missing Secret Service is intentionally rejected; the pytest-only fake backend is not shipped as runtime configuration. Provision the sole local administrator with `python run.py create-admin` before signing in; rotate with `python run.py change-password`.

```sh
python -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -e . -c requirements-lock.txt
python -m pip install -e '.[browser,gmail]' -c requirements-lock.txt  # optional channels
python run.py preflight
python run.py init-db
python run.py
```

For browser-driven live URL extraction, install the Playwright Chromium runtime using the approved Playwright installation procedure for your platform. Local HTML parsing does not require Chromium. See `README.md` and `docs/ENGINEERING_STATUS.md` for supported environment limitations and warnings.

## Archive safety and verification

Archive files intentionally do not include LEADLIFT databases, user data or production secrets. `.env.example` has placeholders only. CRC validation and clean extraction are performed for each archive build; `requirements-lock.txt` is a tested Linux/CPython 3.11 constraints snapshot, not a multi-platform wheel lock.
