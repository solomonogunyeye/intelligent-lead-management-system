"""LEADLIFT launcher with runtime preflight and secure local defaults."""
from __future__ import annotations

import os
import socket
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VENV_PYTHON = ROOT / ".venv" / ("Scripts" if os.name == "nt" else "bin") / ("python.exe" if os.name == "nt" else "python")
if not VENV_PYTHON.exists():
    VENV_PYTHON = Path(sys.executable)

# Prefer the project environment when one exists, including both POSIX and
# Windows venv layouts. Runtime validation still occurs before any data access.
if VENV_PYTHON.exists() and Path(sys.executable).resolve() != VENV_PYTHON.resolve():
    os.execv(str(VENV_PYTHON), [str(VENV_PYTHON), str(Path(__file__).resolve())] + sys.argv[1:])

DB_PATH = ROOT / "leadlift" / "data" / "leadlift.db"
PORT = 8501
URL = f"http://localhost:{PORT}"


def configured_listen_address() -> str:
    """Use loopback by default; non-loopback exposure requires explicit opt-in."""
    address = os.environ.get("LEADLIFT_SERVER_ADDRESS", "127.0.0.1").strip()
    if address not in {"127.0.0.1", "localhost"}:
        raise ValueError("LEADLIFT_SERVER_ADDRESS must be loopback-only (127.0.0.1 or localhost)")
    return address


def check_port(port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.settimeout(0.5)
        return sock.connect_ex(("127.0.0.1", port)) == 0


def _set_runtime_environment() -> None:
    existing = os.environ.get("PYTHONPATH", "")
    paths = [str(ROOT), *(item for item in existing.split(os.pathsep)
                          if item and Path(item).resolve() != ROOT)]
    os.environ["PYTHONPATH"] = os.pathsep.join(paths)
    os.environ.setdefault("DATABASE_PATH", str(DB_PATH))
    os.environ.setdefault("LOG_DIR", str(ROOT / "leadlift" / "data" / "logs"))


def _preflight(require_browser: bool = False) -> bool:
    try:
        from leadlift.preflight import run_preflight
        report = run_preflight(require_browser=require_browser)
    except Exception as exc:
        print(f"LEADLIFT preflight blocked ({type(exc).__name__}). Check the supported runtime and installation.")
        return False
    print(report.render())
    return report.ready


def main() -> int:
    args = sys.argv[1:]
    if args and args[0] in ("-h", "--help"):
        print(
            "Usage: python run.py [preflight [--browser]|init-db|create-admin|reset-admin|change-password|create-api-token|create-api-write-token|rotate-api-token|revoke-api-token|api]\n\n"
            "Without a command, runs preflight, initializes encrypted storage, then starts Streamlit.\n"
            "'preflight' checks readiness without migrating or initializing user data; '--browser' requires Chromium.\n"
            "'init-db' initializes or migrates encrypted storage and exits.\n"
            "'create-admin' securely provisions the single administrator in the OS keyring.\n"
            "'reset-admin' removes all administrator credentials (preserves data and encryption keys).\n"
            "'change-password' rotates the administrator credential.\n"
            "'create-api-token' provisions a one-time-displayed, read-only API token.\n"
            "'create-api-write-token' provisions a one-time-displayed read/write/import/export token.\n"
            "'rotate-api-token' rotates the active token, immediately invalidating the old one.\n"
            "'revoke-api-token' revokes the active token.\n"
            "'api' starts the authenticated loopback-only JSON API on 127.0.0.1:8765.\n"
            "The application and API bind only to loopback; remote/public binding is not supported."
        )
        return 0

    allowed = {"preflight", "init-db", "create-admin", "reset-admin", "change-password", "create-api-token", "create-api-write-token", "rotate-api-token", "revoke-api-token", "api"}
    if args and (args[0] not in allowed or
                 (args[0] == "preflight" and (len(args) > 2 or (len(args) == 2 and args[1] != "--browser"))) or
                 (args[0] != "preflight" and len(args) != 1)):
        print("Usage: python run.py [preflight [--browser]|init-db|create-admin|reset-admin|change-password|create-api-token|create-api-write-token|rotate-api-token|revoke-api-token|api]")
        return 2

    _set_runtime_environment()
    command = args[0] if args else "run"
    require_browser = command == "preflight" and len(args) == 2
    if not _preflight(require_browser=require_browser):
        return 1

    if command == "preflight":
        return 0

    if command in {"create-api-token", "create-api-write-token", "rotate-api-token"}:
        try:
            from leadlift.api import provision_token, rotate_token
            scopes = ("read",) if command == "create-api-token" else ("read", "write", "import", "export")
            token = rotate_token() if command == "rotate-api-token" else provision_token(scopes)
            print("API bearer token (shown once; store securely):")
            print(token)
            print("Scopes: " + ", ".join(scopes))
        except Exception as exc:
            print(f"API token provisioning failed ({type(exc).__name__}).")
            return 1
        return 0

    if command == "revoke-api-token":
        try:
            from leadlift.api import revoke_token
            print("API token revoked." if revoke_token() else "No active API token was found.")
        except Exception as exc:
            print(f"API token revocation failed ({type(exc).__name__}).")
            return 1
        return 0

    if command == "api":
        try:
            from leadlift.logging_config import setup_logging
            from leadlift.config import get_settings
            settings = get_settings()
            setup_logging(log_dir=getattr(settings, "log_dir", None), log_level=getattr(settings, "log_level", "INFO"),
                          max_bytes=getattr(settings, "log_max_bytes", 5 * 1024 * 1024),
                          backup_count=getattr(settings, "log_backup_count", 5))
            from leadlift.db import init_db_with_migrations
            init_db_with_migrations()
            from leadlift.api import serve
            serve()
        except KeyboardInterrupt:
            return 0
        except Exception as exc:
            print(f"API startup blocked ({type(exc).__name__}).")
            return 1

    listen_address = None
    if command == "run":
        try:
            listen_address = configured_listen_address()
        except ValueError as exc:
            print(f"Startup blocked: {exc}")
            return 2

    if command == "change-password":
        import getpass
        from leadlift.auth import rotate_password
        current = getpass.getpass("Current administrator password: ")
        replacement = getpass.getpass("New password (14+ characters): ")
        confirm = getpass.getpass("Confirm new password: ")
        if replacement != confirm:
            print("Passwords do not match")
            return 2
        try:
            rotate_password(current, replacement)
        except (ValueError, RuntimeError, PermissionError) as exc:
            print(f"Password rotation failed: {exc}")
            return 1
        print("Administrator password rotated; existing sessions are revoked on next request.")
        return 0

    if command == "reset-admin":
        import getpass
        from leadlift.auth import delete_admin_credentials
        print("WARNING: This will permanently delete all administrator credentials.")
        print("Customer data, database encryption keys, and API tokens will be PRESERVED.")
        print("You will need to create a new administrator after this operation.")
        confirm = input("Type RESET to confirm: ").strip()
        if confirm != "RESET":
            print("Reset cancelled.")
            return 1
        try:
            deleted = delete_admin_credentials()
            if deleted:
                print("Administrator credentials removed from OS keyring.")
                print("Active sessions have been invalidated.")
            else:
                print("No administrator credentials were found.")
        except Exception as exc:
            print(f"Administrator reset failed ({type(exc).__name__}).")
            return 1
        return 0

    if command == "create-admin":
        import getpass
        from leadlift.auth import create_initial_user
        username = input("Administrator username: ").strip()
        password = getpass.getpass("New password (14+ characters): ")
        confirm = getpass.getpass("Confirm password: ")
        if password != confirm:
            print("Passwords do not match")
            return 2
        try:
            create_initial_user(username, password)
        except (ValueError, RuntimeError) as exc:
            print(f"Administrator provisioning failed: {exc}")
            return 1
        print("Administrator credentials stored in the OS keyring.")
        return 0

    try:
        if command == "run" and check_port(PORT):
            print(f"LEADLIFT appears to be already running at {URL}")
            return 0
        from leadlift.db import init_db_with_migrations
        init_db_with_migrations()
    except Exception as exc:
        # Avoid printing exception strings that could expose paths or sensitive
        # backend details. The preflight report provides actionable categories.
        print(f"LEADLIFT database startup blocked ({type(exc).__name__}); existing data was not reset.")
        return 1

    if command == "init-db":
        print("Encrypted database initialized and migrations applied.")
        return 0

    cmd = [
        str(VENV_PYTHON), "-m", "streamlit", "run", str(ROOT / "leadlift" / "ui.py"),
        "--server.address", listen_address or "127.0.0.1",
        "--server.port", str(PORT),
        "--server.headless", "true",
        "--server.enableCORS", "true",
        "--server.enableXsrfProtection", "true",
    ]
    try:
        subprocess.run(cmd, check=True, cwd=str(ROOT), env=os.environ.copy())
    except KeyboardInterrupt:
        print("LEADLIFT stopped.")
        return 0
    except Exception as exc:
        print(f"LEADLIFT UI startup failed ({type(exc).__name__}).")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
