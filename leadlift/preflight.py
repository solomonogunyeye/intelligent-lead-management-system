"""Secret-free first-run environment checks for LEADLIFT.

These checks fail closed before database initialization and UI startup. They do
not print configuration values, credentials, key material, or filesystem paths.
"""
from __future__ import annotations

import importlib
import os
import platform
import secrets
import sys
import tempfile
from dataclasses import dataclass
from enum import Enum
from pathlib import Path
from typing import Iterable

MINIMUM_PYTHON = (3, 11, 5)


class CheckState(str, Enum):
    READY = "READY"
    LIMITED = "READY WITH OPTIONAL LIMITATIONS"
    BLOCKED = "BLOCKED"
    UNSAFE = "UNSAFE"


@dataclass(frozen=True)
class Check:
    name: str
    state: CheckState
    detail: str


@dataclass(frozen=True)
class PreflightReport:
    checks: tuple[Check, ...]

    @property
    def state(self) -> CheckState:
        states = {check.state for check in self.checks}
        if CheckState.UNSAFE in states:
            return CheckState.UNSAFE
        if CheckState.BLOCKED in states:
            return CheckState.BLOCKED
        if CheckState.LIMITED in states:
            return CheckState.LIMITED
        return CheckState.READY

    @property
    def ready(self) -> bool:
        return self.state in (CheckState.READY, CheckState.LIMITED)

    def render(self) -> str:
        lines = [f"LEADLIFT preflight: {self.state.value}"]
        lines.extend(f"{check.state.value}: {check.name} — {check.detail}" for check in self.checks)
        return "\n".join(lines)


def _os_check() -> Check:
    name = platform.system()
    if name not in {"Windows", "Darwin", "Linux"}:
        return Check("Operating system", CheckState.BLOCKED,
                     f"{name or 'Unknown'} is outside the supported OS-keyring adapter candidates.")
    return Check("Operating system", CheckState.LIMITED,
                 f"{name} has a candidate OS-keyring adapter; this platform requires release-matrix verification.")


def _test_override_check() -> Check:
    if os.environ.get("LEADLIFT_TESTING") == "1":
        return Check("Runtime mode", CheckState.UNSAFE,
                     "The pytest-only LEADLIFT_TESTING override is enabled; refusing production startup.")
    return Check("Runtime mode", CheckState.READY, "Production runtime mode is active.")


def _python_check() -> Check:
    current = sys.version_info[:3]
    version = ".".join(str(part) for part in current)
    if current < MINIMUM_PYTHON:
        return Check("Python runtime", CheckState.BLOCKED,
                     f"CPython >=3.11.5 is required; running {version}.")
    if platform.python_implementation() != "CPython":
        return Check("Python runtime", CheckState.BLOCKED,
                     f"CPython is required; running {platform.python_implementation()} {version}.")
    return Check("Python runtime", CheckState.READY, f"CPython {version} meets the minimum.")


def _stdlib_check() -> Check:
    missing: list[str] = []
    for name in ("ssl", "zlib", "sqlite3"):
        try:
            module = importlib.import_module(name)
            if name == "ssl" and not getattr(module, "OPENSSL_VERSION", None):
                missing.append(name)
            elif name == "zlib" and not getattr(module, "ZLIB_VERSION", None):
                missing.append(name)
            elif name == "sqlite3" and not getattr(module, "sqlite_version", None):
                missing.append(name)
        except Exception:
            missing.append(name)
    if missing:
        return Check("Python standard library", CheckState.BLOCKED,
                     "Required runtime modules unavailable: " + ", ".join(missing) + ".")
    return Check("Python standard library", CheckState.READY,
                 "SSL, zlib, and SQLite modules are operational.")


def _required_imports() -> Check:
    modules = ("streamlit", "pydantic", "pydantic_settings", "sqlcipher3.dbapi2",
               "argon2", "keyring")
    missing: list[str] = []
    for name in modules:
        try:
            importlib.import_module(name)
        except Exception:
            missing.append(name)
    if missing:
        return Check("Application dependencies", CheckState.BLOCKED,
                     "Required modules unavailable: " + ", ".join(missing) + ".")
    return Check("Application dependencies", CheckState.READY,
                 "Required application modules import successfully.")


def _sqlcipher_check() -> Check:
    """Prove SQLCipher encrypts, reopens and checks a disposable database."""
    try:
        import sqlcipher3.dbapi2 as sqlcipher
        handle, filename = tempfile.mkstemp(prefix="leadlift-preflight-", suffix=".db")
        os.close(handle)
        path = Path(filename)
        key = secrets.token_hex(32)
        try:
            try:
                os.chmod(path, 0o600)
            except OSError:
                pass
            conn = sqlcipher.connect(str(path))
            try:
                conn.execute(f"PRAGMA key = \"x'{key}'\"")
                cipher = conn.execute("PRAGMA cipher_version").fetchone()
                if not cipher or not cipher[0]:
                    raise RuntimeError("SQLCipher is not active")
                conn.execute("CREATE TABLE preflight_probe (value INTEGER NOT NULL)")
                conn.execute("INSERT INTO preflight_probe VALUES (1)")
                conn.commit()
            finally:
                conn.close()
            if path.read_bytes()[:16] == b"SQLite format 3\x00":
                raise RuntimeError("Encrypted database has a plaintext SQLite header")
            reopened = sqlcipher.connect(str(path))
            try:
                reopened.execute(f"PRAGMA key = \"x'{key}'\"")
                if reopened.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                    raise RuntimeError("SQLCipher integrity check failed")
                if reopened.execute("SELECT value FROM preflight_probe").fetchone()[0] != 1:
                    raise RuntimeError("SQLCipher reopen verification failed")
            finally:
                reopened.close()
        finally:
            path.unlink(missing_ok=True)
    except Exception as exc:
        return Check("SQLCipher", CheckState.BLOCKED,
                     f"Encrypted create/reopen/integrity check failed ({type(exc).__name__}).")
    return Check("SQLCipher", CheckState.READY, "Encrypted create, reopen, and integrity checks passed.")


def _safe_backend_label(backend: object) -> str:
    cls = type(backend)
    return f"{cls.__module__}.{cls.__name__}"


def _keyring_check() -> Check:
    """Exercise a temporary random OS-keyring item without exposing its value."""
    try:
        from leadlift.key_management import get_secure_backend
        backend = get_secure_backend()
        service = "LEADLIFT_PREFLIGHT"
        name = secrets.token_urlsafe(24)
        value = secrets.token_hex(32)
        try:
            backend.set_password(service, name, value)
            if backend.get_password(service, name) != value:
                raise RuntimeError("Credential round-trip verification failed")
        finally:
            try:
                backend.delete_password(service, name)
                if backend.get_password(service, name) is not None:
                    raise RuntimeError("Temporary keyring probe item remained after deletion")
            except Exception as exc:
                raise RuntimeError("Temporary credential cleanup failed") from exc
    except Exception as exc:
        return Check("OS keyring", CheckState.BLOCKED,
                     "Install/unlock a supported OS credential service and allow the application user access "
                     f"({type(exc).__name__}).")
    return Check("OS keyring", CheckState.READY,
                 f"Credential round-trip succeeded using {_safe_backend_label(backend)}.")


def _data_directory_check() -> Check:
    try:
        from leadlift.config import get_settings
        settings = get_settings()
        directory = Path(settings.database_path).expanduser().resolve().parent
        directory.mkdir(parents=True, exist_ok=True)
        handle, probe = tempfile.mkstemp(prefix=".leadlift-write-check-", dir=directory)
        os.close(handle)
        Path(probe).unlink()
    except Exception as exc:
        return Check("Application data directory", CheckState.BLOCKED,
                     f"The configured data directory is not writable ({type(exc).__name__}).")
    return Check("Application data directory", CheckState.READY,
                 "The configured database directory is writable.")


def _stored_database_key() -> tuple[object | None, Check | None]:
    try:
        from leadlift.key_management import KEY_NAME, KEY_SERVICE, get_secure_backend
        backend = get_secure_backend()
        value = backend.get_password(KEY_SERVICE, KEY_NAME)
        if value is not None:
            if not isinstance(value, str) or len(value) != 64 or len(bytes.fromhex(value)) != 32:
                return None, Check("Database key state", CheckState.UNSAFE,
                                   "Stored database key material is invalid; automatic replacement is refused.")
        return value, None
    except Exception as exc:
        return None, Check("Database key state", CheckState.BLOCKED,
                           f"Database key state could not be verified ({type(exc).__name__}).")


def _database_key_state() -> Check:
    """Do not create a new key when an existing encrypted DB lacks one."""
    try:
        from leadlift.config import get_settings
        settings = get_settings()
        key, error = _stored_database_key()
        if error:
            return error
        path = Path(settings.database_path).expanduser()
        if path.exists() and key is None:
            try:
                is_plaintext = path.read_bytes()[:16] == b"SQLite format 3\x00"
            except OSError:
                return Check("Database key state", CheckState.UNSAFE,
                             "An existing database cannot be safely inspected; refusing automatic reinitialization.")
            if is_plaintext:
                return Check("Database key state", CheckState.LIMITED,
                             "A legacy plaintext SQLite database was detected; only the guarded staged encryption migration may proceed.")
            return Check("Database key state", CheckState.UNSAFE,
                         "An existing encrypted database has no stored key; refusing automatic reinitialization.")
        if key is None:
            return Check("Database key state", CheckState.LIMITED,
                         "No database key is provisioned yet; first-run initialization will create it in the OS keyring.")
    except Exception as exc:
        return Check("Database key state", CheckState.BLOCKED,
                     f"Database key state could not be verified ({type(exc).__name__}).")
    return Check("Database key state", CheckState.READY, "Database key material is available in the OS keyring.")


def _existing_database_check() -> Check:
    """Verify an existing encrypted database read-only; never create/replace it."""
    try:
        from leadlift.config import get_settings
        settings = get_settings()
        path = Path(settings.database_path).expanduser().resolve()
        if not path.exists():
            return Check("Existing database", CheckState.READY, "No existing database needs an integrity check.")
        try:
            if path.read_bytes()[:16] == b"SQLite format 3\x00":
                return Check("Existing database", CheckState.LIMITED,
                             "Legacy plaintext file detected; the guarded migration will validate it before conversion.")
        except OSError as exc:
            return Check("Existing database", CheckState.UNSAFE,
                         f"Existing database cannot be inspected ({type(exc).__name__}); no initialization is permitted.")
        key, error = _stored_database_key()
        if error:
            return Check("Existing database", error.state,
                         "Database key state could not be verified; existing data must not be reinitialized.")
        if key is None:
            return Check("Existing database", CheckState.UNSAFE,
                         "Encrypted database key is missing; refusing automatic reinitialization.")
        import sqlcipher3.dbapi2 as sqlcipher
        connection = sqlcipher.connect(path.as_uri() + "?mode=ro", uri=True)
        try:
            connection.execute(f"PRAGMA key = \"x'{key}'\"")
            connection.execute("SELECT count(*) FROM sqlite_master").fetchone()
            if connection.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
                raise RuntimeError("Database integrity check failed")
        finally:
            connection.close()
    except Exception as exc:
        return Check("Existing database", CheckState.UNSAFE,
                     f"Existing database could not be verified ({type(exc).__name__}); refusing automatic reinitialization.")
    return Check("Existing database", CheckState.READY, "Existing SQLCipher database opened read-only and passed integrity checks.")


def _browser_check() -> Check:
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(headless=True)
            browser.close()
    except Exception as exc:
        return Check("Browser extraction", CheckState.BLOCKED,
                     f"Playwright Chromium is required by this preflight but cannot launch ({type(exc).__name__}).")
    return Check("Browser extraction", CheckState.READY, "Playwright Chromium launches successfully.")


def run_preflight(*, require_browser: bool = False) -> PreflightReport:
    """Inspect runtime readiness without initializing or migrating user data."""
    checks: list[Check] = [
        _os_check(),
        _test_override_check(),
        _python_check(),
        _stdlib_check(),
        _required_imports(),
        _sqlcipher_check(),
        _data_directory_check(),
        _keyring_check(),
        _database_key_state(),
        _existing_database_check(),
    ]
    if require_browser:
        checks.append(_browser_check())
    else:
        checks.append(Check("Browser extraction", CheckState.LIMITED,
                            "Not required for core workflows; pass --browser to require Chromium."))
    return PreflightReport(tuple(checks))


def main(argv: Iterable[str] | None = None) -> int:
    import argparse
    parser = argparse.ArgumentParser(description="Check LEADLIFT environment readiness without initializing application data.")
    parser.add_argument("--browser", action="store_true", help="also require a working Playwright Chromium installation")
    args = parser.parse_args(list(argv) if argv is not None else None)
    report = run_preflight(require_browser=args.browser)
    print(report.render())
    return 0 if report.ready else 1


if __name__ == "__main__":
    raise SystemExit(main())
