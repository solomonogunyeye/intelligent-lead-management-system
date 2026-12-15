"""LEADLIFT — SQLite database layer with initialization, migration, and connection management."""

from __future__ import annotations

import json
import os
import secrets
import sqlite3
import sqlcipher3.dbapi2 as sqlcipher
import tempfile
import threading
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from leadlift.config import get_settings
from leadlift.logging_config import get_logger, safe_log
from leadlift.key_management import get_db_key, get_secure_backend, is_secure_backend
import logging

_logger = get_logger("db")
# Coordinates connection scopes, backups and atomic restore within this process.
_DATABASE_LIFECYCLE_LOCK = threading.RLock()


SCHEMA_VERSION = 7


# ---------------------------------------------------------------------------
# Canonical database-path safety policy
# ---------------------------------------------------------------------------

# Protected persistent databases that must never be destroyed or migrated
# by test or destructive operations. Paths are resolved canonically to
# defeat .., relative paths, symlinks, and non-existing-path bypasses.
# The candidate database path is derived dynamically from this module's
# location; known absolute paths for other protected locations are listed
# as additional defence in depth.
_CANDIDATE_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "leadlift.db"

_PROTECTED_DB_BASES: tuple[Path, ...] = (
    _CANDIDATE_DB_PATH,
    # Resolve the profile at runtime so the safety policy contains no account name.
    Path.home() / "Projects/Test/leadlift/data/leadlift.db",
    Path.home() / "Projects/Test/leadlift_recovery/leadlift/data/leadlift.db",
)

# Each protected database and all of its sidecars (plaintext backup,
# encrypted variant, WAL, SHM, journal) are protected.
_PROTECTED_SUFFIXES: tuple[str, ...] = (
    "",
    ".plaintext.bak",
    ".encrypted",
    ".db-wal",
    ".db-shm",
    ".db-journal",
)


def _build_protected_paths() -> frozenset[Path]:
    """Build the full set of protected paths including sidecars."""
    protected: set[Path] = set()
    for base in _PROTECTED_DB_BASES:
        resolved_base = base.resolve()
        for suffix in _PROTECTED_SUFFIXES:
            protected.add(Path(str(resolved_base) + suffix))
    return frozenset(protected)


PROTECTED_PATHS: frozenset[Path] = _build_protected_paths()


# System temporary directory, resolved canonically. All test-owned
# temporary roots must reside within this hierarchy to prevent
# capabilities from being issued against persistent application data.
_SYSTEM_TEMP_DIR: Path = Path(tempfile.gettempdir()).resolve()


# Private registry of legitimately issued reset capabilities.
# Keyed by capability token; value is the capability object itself.
# This registry is the sole source of truth for reset authorization:
# merely being an instance of _DatabaseResetCapability never authorizes
# a reset. Only capabilities present in this registry are valid.
_ISSUED_RESET_CAPABILITIES: dict[bytes, _DatabaseResetCapability] = {}


def _resolve_db_path(path: str | Path) -> Path:
    """Resolve a database path canonically.

    Handles relative paths, ``..`` components, symlinks, and
    non-existing paths. Returns the absolute resolved path.
    """
    return Path(path).resolve()


def _assert_not_protected(db_path: str | Path) -> None:
    """Reject destructive operations against protected persistent databases.

    Raises RuntimeError if db_path resolves to a protected path or any of
    its sidecars.
    """
    resolved = _resolve_db_path(db_path)
    protected_match = resolved in PROTECTED_PATHS
    # Protect forensic snapshots with the known LEADLIFT layout without baking
    # the original host's timestamp or username into source control.
    if not protected_match:
        parts = tuple(part.casefold() for part in resolved.parts)
        protected_leaf_names = {"leadlift.db" + suffix for suffix in _PROTECTED_SUFFIXES}
        protected_match = any(
            part.startswith("leadlift_forensic_snapshot_")
            and parts[index + 1:index + 3] == ("leadlift", "data")
            and index + 3 < len(parts)
            and parts[index + 3] in protected_leaf_names
            for index, part in enumerate(parts)
        )
    if protected_match:
        raise RuntimeError(
            "Destructive database operation blocked: "
            f"{db_path} resolves to a protected persistent database or sidecar"
        )


class _DatabaseResetCapability:
    """Capability object authorizing a destructive database reset.

    Bound to a specific canonical target path and canonical temporary
    root directory. The constructor is public so that
    _issue_reset_capability() can create instances, but instance
    construction alone does NOT confer authorization. A capability is
    valid only when it is present in _ISSUED_RESET_CAPABILITIES and has
    not been consumed. reset_db() validates against this registry before
    any destructive action.

    Trust boundary: this mechanism protects against accidental misuse
    and ordinary caller forgery. It is not a security boundary against
    malicious code executing with unrestricted access inside the same
    Python process — Python has no truly inaccessible members.
    """

    __slots__ = ("_token", "_target_path", "_temp_root")

    def __init__(self, token: bytes, target_path: Path, temp_root: Path):
        self._token = token
        self._target_path = target_path
        self._temp_root = temp_root

    @property
    def target_path(self) -> Path:
        return self._target_path

    @property
    def temp_root(self) -> Path:
        return self._temp_root


def _issue_reset_capability(target_path: str | Path, temp_root: str | Path) -> _DatabaseResetCapability:
    """Issue a capability authorizing reset of target_path within temp_root.

    Only function that can create a valid capability. Resolves all paths
    canonically, validates that target is within temp_root, and that neither
    is a protected path. Does not perform any destructive action.
    """
    resolved_target = _resolve_db_path(target_path)
    resolved_root = _resolve_db_path(temp_root)

    _assert_not_protected(resolved_target)
    _assert_not_protected(resolved_root)

    if not resolved_root.exists():
        raise RuntimeError(
            f"Temporary root {temp_root} does not exist"
        )
    if not resolved_root.is_dir():
        raise RuntimeError(
            f"Temporary root {temp_root} is not a directory"
        )

    # The temporary root must reside within the system temporary
    # directory to prevent capabilities from being issued against
    # persistent application data directories.
    try:
        resolved_root.relative_to(_SYSTEM_TEMP_DIR)
    except ValueError:
        raise RuntimeError(
            f"Temporary root {temp_root} is not within the system "
            f"temporary directory {_SYSTEM_TEMP_DIR}"
        )

    try:
        resolved_target.relative_to(resolved_root)
    except ValueError:
        raise RuntimeError(
            f"Target {target_path} is not within temporary root {temp_root}"
        )

    token = secrets.token_bytes(32)
    capability = _DatabaseResetCapability(token, resolved_target, resolved_root)
    _ISSUED_RESET_CAPABILITIES[token] = capability
    return capability


def _revoke_reset_capability(capability: _DatabaseResetCapability) -> None:
    """Revoke a capability from the issuance registry.

    Safe to call on already-consumed capabilities. Only revokes the
    exact object instance registered under its token. Never performs
    any database deletion.
    """
    if capability is None or not isinstance(capability, _DatabaseResetCapability):
        return
    registered = _ISSUED_RESET_CAPABILITIES.get(capability._token)
    if registered is capability:
        del _ISSUED_RESET_CAPABILITIES[capability._token]


def _connect_db(path) -> sqlite3.Connection:
    """Open an encrypted SQLite database."""
    key = get_db_key()
    conn = sqlcipher.connect(str(path))
    try:
        conn.execute('PRAGMA key = "x\'{}\'"'.format(key))
        conn.execute("SELECT count(*) FROM sqlite_master").fetchone()
        os.chmod(path,0o600)
    except Exception:
        conn.close()
        raise
    conn.row_factory = sqlcipher.Row
    def _audit_actor():
        try:
            from leadlift.auth import current_user
            return current_user() or "system"
        except Exception:
            return "system"
    conn.create_function("leadlift_actor",0,_audit_actor)
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def _connect_backup_db(path) -> sqlite3.Connection:
    """Open a backup read-only with current or legacy backup encryption key.

    Backups created before the dedicated backup key was introduced used the
    database key. Only already-present keyring entries are tried; inspecting a
    backup must never provision or replace either encryption key.
    """
    from leadlift.key_management import (
        BACKUP_KEY_NAME, BACKUP_KEY_SERVICE, KEY_NAME, KEY_SERVICE, get_secure_backend,
    )
    backend = get_secure_backend()
    candidates: list[str] = []
    for service, name in ((BACKUP_KEY_SERVICE, BACKUP_KEY_NAME), (KEY_SERVICE, KEY_NAME)):
        try:
            key = backend.get_password(service, name)
        except Exception as exc:
            raise RuntimeError("Backup encryption key state could not be verified") from exc
        if key is None:
            continue
        try:
            if not isinstance(key, str) or len(bytes.fromhex(key)) != 32:
                continue
        except ValueError:
            continue
        if key not in candidates:
            candidates.append(key)
    if not candidates:
        raise RuntimeError("No existing key is available to open this backup")

    backup_path = Path(path).resolve()
    uri = backup_path.as_uri() + "?mode=ro"
    failures: list[Exception] = []
    for key in candidates:
        conn = None
        try:
            conn = sqlcipher.connect(uri, uri=True)
            conn.execute('PRAGMA key = "x\'{}\'"'.format(key))
            conn.execute("SELECT count(*) FROM sqlite_master").fetchone()
            conn.row_factory = sqlcipher.Row
            conn.execute("PRAGMA foreign_keys=ON")
            return conn
        except Exception as exc:
            failures.append(exc)
            if conn is not None:
                conn.close()
    raise RuntimeError("Backup could not be opened with an available key") from failures[-1]


def _migrate_plaintext_db_if_needed() -> None:
    """Migrate an existing plaintext database to encrypted storage."""
    settings = get_settings()
    db_path = Path(settings.database_path)
    if not db_path.exists():
        return
    try:
        conn = _connect_db(db_path)
        conn.close()
        return  # Already encrypted; no migration needed.
    except Exception as encrypted_error:
        # Never guess that a database is plaintext just because decryption
        # failed: a wrong/missing key must not trigger a conversion attempt.
        try:
            with db_path.open("rb") as header:
                is_plaintext_sqlite = header.read(16) == b"SQLite format 3\x00"
        except OSError as exc:
            raise RuntimeError("Database could not be safely inspected") from exc
        if not is_plaintext_sqlite:
            raise RuntimeError("Encrypted database could not be opened with the configured key; refusing migration") from encrypted_error

    _assert_not_protected(db_path)
    # Restrict legacy plaintext data before creating or moving copies.
    try:
        os.chmod(db_path,0o600)
    except OSError as exc:
        raise RuntimeError("Plaintext database permissions could not be secured") from exc
    # Read-only validation before copying; this path is only for the explicit
    # legacy plaintext SQLite format. Never overwrite an existing stage/backup.
    plain_conn = None
    try:
        plain_conn = sqlite3.connect(f"file:{db_path.resolve()}?mode=ro", uri=True)
        integrity = plain_conn.execute("PRAGMA integrity_check").fetchone()
        if not integrity or integrity[0] != "ok":
            raise RuntimeError("Plaintext database failed integrity check; refusing migration")
        dump = list(plain_conn.iterdump())
    finally:
        if plain_conn:
            plain_conn.close()
    stage_fd, stage_name = tempfile.mkstemp(prefix=f".{db_path.name}.encrypted-", dir=str(db_path.parent))
    os.close(stage_fd)
    encrypted_path = Path(stage_name)
    enc_conn = None
    try:
        enc_conn = sqlcipher.connect(str(encrypted_path))
        enc_conn.execute('PRAGMA key = "x\'{}\'"'.format(get_db_key()))
        for statement in dump:
            if statement.strip():
                enc_conn.execute(statement)
        enc_conn.commit()
    finally:
        if enc_conn:
            enc_conn.close()
    os.chmod(encrypted_path, 0o600)
    verify_conn = None
    try:
        verify_conn = _connect_db(encrypted_path)
        if verify_conn.execute("PRAGMA integrity_check").fetchone()[0] != "ok":
            raise RuntimeError("Encrypted migration failed integrity verification")
    finally:
        if verify_conn:
            verify_conn.close()
    backup_path = db_path.with_name(db_path.name + ".plaintext.bak")
    if backup_path.exists():
        raise RuntimeError("Plaintext migration backup already exists; refusing to overwrite")
    # On Windows, file locks may persist briefly after close; retry replace.
    max_attempts = 5
    for attempt in range(max_attempts):
        try:
            os.replace(db_path, backup_path)
            break
        except PermissionError:
            if attempt == max_attempts - 1:
                raise
            import time
            time.sleep(0.1 * (attempt + 1))
    try:
        for attempt in range(max_attempts):
            try:
                os.replace(encrypted_path, db_path)
                break
            except PermissionError:
                if attempt == max_attempts - 1:
                    raise
                import time
                time.sleep(0.1 * (attempt + 1))
        os.chmod(db_path, 0o600)
    except Exception:
        if backup_path.exists():
            os.replace(backup_path, db_path)
        raise
    except Exception:
        if enc_conn:
            enc_conn.close()
        encrypted_path.unlink(missing_ok=True)
        raise


def _open_connection() -> sqlite3.Connection:
    """Private raw connection constructor used only after an auth/system gate."""
    settings=get_settings()
    settings.ensure_db_dir()
    _migrate_plaintext_db_if_needed()
    return _connect_db(settings.database_path)


def _enforce_api_read_only(conn: sqlite3.Connection) -> None:
    """Make API read/export operation connections SQL read-only as defense in depth."""
    try:
        from leadlift.api import _API_PRINCIPAL, _API_OPERATION
        if _API_PRINCIPAL.get() is not None and _API_OPERATION.get() in {"read", "export"}:
            conn.execute("PRAGMA query_only = ON")
    except ImportError:
        return


def get_connection() -> sqlite3.Connection:
    """Open a connection for an authenticated operator."""
    from leadlift.auth import authorize
    authorize("database.access","workspace")
    conn = _open_connection()
    try:
        _enforce_api_read_only(conn)
    except Exception:
        conn.close()
        raise
    return conn


@contextmanager
def _database_scope(*, authenticated: bool) -> Iterator[sqlite3.Connection]:
    if authenticated:
        from leadlift.auth import authorize
        authorize("database.access","workspace")
    with _DATABASE_LIFECYCLE_LOCK:
        conn=_open_connection()
        try:
            _enforce_api_read_only(conn)
            yield conn
        finally:
            conn.close()


@contextmanager
def get_db() -> Iterator[sqlite3.Connection]:
    """Authenticated DB boundary plus process-local backup/restore coordination."""
    with _database_scope(authenticated=True) as conn:
        yield conn


@contextmanager
def _system_db_scope() -> Iterator[sqlite3.Connection]:
    """Private bootstrap/migration scope; never used by request handlers."""
    with _database_scope(authenticated=False) as conn:
        yield conn


def get_schema_version() -> int:
    """Get the current schema version from the database."""
    with get_db() as conn:
        try:
            row = conn.execute("SELECT version FROM schema_version WHERE id = 1").fetchone()
            return row["version"] if row else 0
        except sqlite3.OperationalError:
            return 0


def set_schema_version(version: int) -> None:
    """Set the schema version in the database."""
    with get_db() as conn:
        conn.execute("""
            INSERT OR REPLACE INTO schema_version (id, version, updated_at)
            VALUES (1, ?, datetime('now'))
        """, (version,))
        conn.commit()


def _init_db_schema(conn: sqlite3.Connection) -> None:
    """Run schema initialization on an open connection."""
    schema_path = Path(__file__).parent / "schema.sql"
    with open(schema_path, "r", encoding="utf-8") as f:
        schema_sql = f.read()
    conn.executescript(schema_sql)
    conn.execute("""
        CREATE TABLE IF NOT EXISTS schema_version (
            id INTEGER PRIMARY KEY CHECK (id = 1),
            version INTEGER NOT NULL DEFAULT 0,
            updated_at TEXT NOT NULL DEFAULT (datetime('now'))
        )
    """)
    conn.commit()


def init_db(db_path: str | Path | None = None) -> None:
    """Initialize the database from schema.sql.

    If db_path is None, uses settings.database_path (production behaviour).
    If db_path is provided, initializes that specific database after
    validating it is not a protected persistent database.
    """
    if db_path is not None:
        _assert_not_protected(db_path)
        path = _resolve_db_path(db_path)
        conn = _connect_db(path)
        try:
            _init_db_schema(conn)
        finally:
            conn.close()
    else:
        with _system_db_scope() as conn:
            _init_db_schema(conn)


def _get_schema_version_from_conn(conn: sqlite3.Connection) -> int:
    """Get schema version from an open connection."""
    try:
        row = conn.execute("SELECT version FROM schema_version WHERE id = 1").fetchone()
        return row["version"] if row else 0
    except sqlite3.OperationalError:
        return 0


def _set_schema_version_on_conn(conn: sqlite3.Connection, version: int) -> None:
    """Set schema version on an open connection."""
    conn.execute("""
        INSERT OR REPLACE INTO schema_version (id, version, updated_at)
        VALUES (1, ?, datetime('now'))
    """, (version,))



def _apply_migrations(conn: sqlite3.Connection) -> None:
    """Run migrations on an open connection."""
    current_version = _get_schema_version_from_conn(conn)

    if current_version >= SCHEMA_VERSION:
        return

    if current_version < 2:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS response_drafts (
                draft_id TEXT PRIMARY KEY,
                inquiry_id TEXT NOT NULL,
                draft_text TEXT NOT NULL,
                generated_by TEXT NOT NULL,
                model TEXT,
                status TEXT NOT NULL DEFAULT 'draft',
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now')),
                FOREIGN KEY (inquiry_id) REFERENCES inquiries(inquiry_id)
            )
        """)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_response_drafts_inquiry ON response_drafts(inquiry_id)
        """)

    if current_version < 3:
        cols = [r[1] for r in conn.execute("PRAGMA table_info(inquiries)").fetchall()]
        if "text_fingerprint" not in cols:
            conn.execute("""
                ALTER TABLE inquiries ADD COLUMN text_fingerprint TEXT
            """)
        conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_inquiries_text_fingerprint ON inquiries(text_fingerprint)
        """)

    if current_version < 4:
        collisions = conn.execute("""
            SELECT source, source_message_id, COUNT(*) as c
            FROM inquiries
            WHERE source_message_id IS NOT NULL
            GROUP BY source, source_message_id
            HAVING c > 1
        """).fetchall()
        if collisions:
            raise RuntimeError(
                "Migration v3->v4 failed: " + str(len(collisions)) + " duplicate pairs found."
            )
        conn.execute("""
            CREATE UNIQUE INDEX IF NOT EXISTS idx_inquiries_source_message
            ON inquiries(source, source_message_id)
            WHERE source_message_id IS NOT NULL AND source_message_id != ''
        """)

    if current_version < 5:
        migration_statements = """
            CREATE TABLE IF NOT EXISTS customers (
                customer_id TEXT PRIMARY KEY,
                display_name TEXT NOT NULL,
                email TEXT,
                phone TEXT,
                organization TEXT,
                merged_into TEXT REFERENCES customers(customer_id),
                created_at TEXT NOT NULL DEFAULT (datetime('now')),
                updated_at TEXT NOT NULL DEFAULT (datetime('now'))
            );
            CREATE INDEX IF NOT EXISTS idx_customers_email ON customers(email);
            CREATE TABLE IF NOT EXISTS customer_notes (
                note_id TEXT PRIMARY KEY, customer_id TEXT NOT NULL REFERENCES customers(customer_id),
                note TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );
            CREATE TABLE IF NOT EXISTS communication_templates (
                template_id TEXT PRIMARY KEY, name TEXT NOT NULL, category TEXT NOT NULL,
                body TEXT NOT NULL, updated_at TEXT NOT NULL DEFAULT (datetime('now'))
            );
            CREATE TABLE IF NOT EXISTS saved_views (
                view_id TEXT PRIMARY KEY, name TEXT NOT NULL, filters_json TEXT NOT NULL,
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );
            CREATE TABLE IF NOT EXISTS audit_events (
                event_id TEXT PRIMARY KEY, action TEXT NOT NULL, entity_type TEXT NOT NULL,
                entity_id TEXT NOT NULL, details_json TEXT NOT NULL DEFAULT '{}',
                created_at TEXT NOT NULL DEFAULT (datetime('now'))
            );
            CREATE TABLE IF NOT EXISTS followup_rules (
                rule_id TEXT PRIMARY KEY, name TEXT NOT NULL, status TEXT NOT NULL,
                delay_hours INTEGER NOT NULL CHECK(delay_hours BETWEEN 1 AND 8760),
                active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1))
            );
        """.split(";")
        for statement in migration_statements:
            if statement.strip():
                conn.execute(statement)
        inquiry_cols = [row[1] for row in conn.execute("PRAGMA table_info(inquiries)").fetchall()]
        if "customer_id" not in inquiry_cols:
            conn.execute("ALTER TABLE inquiries ADD COLUMN customer_id TEXT REFERENCES customers(customer_id)")

    if current_version < 6:
        conn.execute("""CREATE TABLE IF NOT EXISTS pipeline_stages (
            status TEXT PRIMARY KEY, position INTEGER NOT NULL UNIQUE,
            active INTEGER NOT NULL DEFAULT 1 CHECK(active IN (0,1)),
            updated_at TEXT NOT NULL DEFAULT (datetime('now'))
        )""")
        conn.execute("""CREATE TABLE IF NOT EXISTS pipeline_transitions (
            from_status TEXT NOT NULL, to_status TEXT NOT NULL,
            enabled INTEGER NOT NULL DEFAULT 1 CHECK(enabled IN (0,1)),
            PRIMARY KEY(from_status,to_status)
        )""")
        from leadlift.models import InquiryStatus
        statuses=list(InquiryStatus)
        for position, stage in enumerate(statuses):
            conn.execute("INSERT OR IGNORE INTO pipeline_stages(status,position,active) VALUES(?,?,1)", (stage.value,position))
        for source, targets in InquiryStatus.valid_transitions().items():
            for target in targets:
                conn.execute("INSERT OR IGNORE INTO pipeline_transitions(from_status,to_status,enabled) VALUES(?,?,1)",
                             (source.value,target.value))

    if current_version < 7:
        audit_cols={row["name"] for row in conn.execute("PRAGMA table_info(audit_events)")}
        if "actor_id" not in audit_cols:
            conn.execute("ALTER TABLE audit_events ADD COLUMN actor_id TEXT")
        conn.execute("DROP TRIGGER IF EXISTS trg_audit_actor")
        conn.execute("""CREATE TRIGGER trg_audit_actor AFTER INSERT ON audit_events
            WHEN NEW.actor_id IS NULL BEGIN
              UPDATE audit_events SET actor_id=leadlift_actor() WHERE event_id=NEW.event_id;
            END""")

    _set_schema_version_on_conn(conn, SCHEMA_VERSION)


def _run_migrations(conn: sqlite3.Connection) -> None:
    """Apply all outstanding schema changes atomically."""
    if _get_schema_version_from_conn(conn) >= SCHEMA_VERSION:
        return
    conn.execute("BEGIN IMMEDIATE")
    try:
        _apply_migrations(conn)
        conn.commit()
    except Exception:
        conn.rollback()
        raise


def migrate_db(db_path: str | Path | None = None) -> None:
    """Run migrations to bring database to current schema version.

    If db_path is None, uses settings.database_path (production behaviour).
    If db_path is provided, migrates that specific database after
    validating it is not a protected persistent database.
    """
    if db_path is not None:
        _assert_not_protected(db_path)
        path = _resolve_db_path(db_path)
        conn = _connect_db(path)
        try:
            _run_migrations(conn)
        finally:
            conn.close()
    else:
        with _system_db_scope() as conn:
            _run_migrations(conn)


def init_db_with_migrations(db_path: str | Path | None = None) -> None:
    """Initialize database and run migrations.

    If db_path is None, uses settings.database_path (production behaviour).
    If db_path is provided, initializes and migrates that specific database
    after validating it is not a protected persistent database.
    """
    init_db(db_path=db_path)
    migrate_db(db_path=db_path)


def reset_db(
    db_path: str | Path,
    *,
    capability: _DatabaseResetCapability | None = None,
) -> None:
    """Reset the database (for testing). Deletes and reinitializes.

    Requires an explicit db_path and a valid, single-use
    _DatabaseResetCapability issued by _issue_reset_capability() for
    that exact path within its authorized temporary directory.

    The capability is validated against the private issuance registry
    and consumed (removed from the registry) before any destructive
    file operation. A consumed capability cannot authorize a second
    reset.

    Rejects protected persistent databases and sidecars before any
    destructive action.
    """
    # 1. Validate capability type.
    if capability is None or not isinstance(capability, _DatabaseResetCapability):
        raise RuntimeError(
            "Destructive database reset requires a valid "
            "_DatabaseResetCapability issued by _issue_reset_capability()."
        )

    # 2. Validate registry membership and exact object identity.
    # Merely constructing a _DatabaseResetCapability does not authorize
    # a reset; the capability must be present in the private registry.
    registered = _ISSUED_RESET_CAPABILITIES.get(capability._token)
    if registered is None or registered is not capability:
        raise RuntimeError(
            "Destructive database reset failed: capability is not registered "
            "or has already been consumed."
        )

    # 3. Validate canonical target path and temporary-root containment
    # using the registered bindings (not the caller-supplied object).
    path = _resolve_db_path(db_path)
    if path != registered.target_path:
        raise RuntimeError(
            f"Capability is bound to {registered.target_path}, not {path}"
        )
    try:
        path.relative_to(registered.temp_root)
    except ValueError:
        raise RuntimeError(
            f"Path {path} is not within capability's temporary root "
            f"{registered.temp_root}"
        )

    # 4. Validate protected-path conditions for the target and every
    # sidecar that would be deleted.
    _assert_not_protected(path)
    for suffix in ("", ".plaintext.bak", ".encrypted", ".db-wal", ".db-shm", ".db-journal"):
        sidecar_path = Path(str(path) + suffix)
        _assert_not_protected(sidecar_path)

    # 5. Consume the capability before any destructive file operation.
    # Removal happens before unlink so a failed deletion cannot
    # accidentally restore authorization.
    del _ISSUED_RESET_CAPABILITIES[capability._token]

    # 6. Perform the authorized reset.
    # Remove every sidecar that could accompany the database file so a
    # freshly initialized database starts clean with no stale WAL,
    # SHM, or journal state.
    for suffix in ("", ".plaintext.bak", ".encrypted", ".db-wal", ".db-shm", ".db-journal"):
        sidecar_path = Path(str(path) + suffix)
        if sidecar_path.exists():
            sidecar_path.unlink()

    init_db_with_migrations(db_path=path)


def _create_backup_locked() -> dict:
    """Create a verified backup of the SQLCipher database.

    Uses SQLite's online backup API for safe concurrent access.
    Returns a dict with success status, path, integrity results, and any error.
    """
    import shutil
    from datetime import datetime

    settings = get_settings()
    db_path = Path(settings.database_path)

    if not db_path.exists():
        safe_log(_logger, logging.WARNING, "Database file does not exist: %s", db_path)
        return {"success": False, "error": "Database file does not exist"}

    # Determine backup directory
    try:
        backup_dir = Path(settings.backup_dir)
        backup_dir.mkdir(parents=True, exist_ok=True)
    except (OSError, FileExistsError) as e:
        return {"success": False, "error": f"Cannot create backup directory: {e}"}

    # Generate unique timestamped filename
    import uuid
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    unique_suffix = uuid.uuid4().hex[:8]
    backup_name = f"leadlift_backup_{timestamp}_{unique_suffix}.db"
    backup_path = backup_dir / backup_name

    # Ensure no overwrite (shouldn't happen with uuid, but be safe)
    counter = 1
    while backup_path.exists():
        backup_path = backup_dir / f"leadlift_backup_{timestamp}_{unique_suffix}_{counter}.db"
        counter += 1

    # Write to temp file first (unique name to avoid concurrent collisions)
    tmp_path = backup_dir / f".tmp_{backup_name}_{unique_suffix}"
    if tmp_path.exists():
        tmp_path.unlink()

    source_conn = None
    dest_conn = None
    try:
        source_conn = _connect_db(db_path)
        from leadlift.key_management import get_backup_key
        dest_conn = sqlcipher.connect(str(tmp_path))
        dest_conn.execute('PRAGMA key = "x\'{}\'"'.format(get_backup_key()))
        source_conn.backup(dest_conn)
        dest_conn.commit()

        # Verify integrity
        integrity_result = dest_conn.execute("PRAGMA integrity_check").fetchone()
        integrity_ok = integrity_result[0] == "ok" if integrity_result else False

        fk_result = dest_conn.execute("PRAGMA foreign_key_check").fetchall()
        fk_ok = len(fk_result) == 0

        if not integrity_ok or not fk_ok:
            # Close connection before cleanup
            if dest_conn:
                dest_conn.close()
                dest_conn = None
            # Remove temp file
            if tmp_path.exists():
                tmp_path.unlink()
            errors = []
            if not integrity_ok:
                errors.append(f"integrity_check: {integrity_result[0] if integrity_result else 'unknown'}")
            if not fk_ok:
                errors.append(f"foreign_key_check: {len(fk_result)} violations")
            return {"success": False, "error": "; ".join(errors)}

        # Promote temp file to final name
        # Close dest connection before rename (Windows file locking)
        if dest_conn:
            dest_conn.close()
            dest_conn = None

        tmp_path.rename(backup_path)

        # Apply retention (failure here does not invalidate the backup)
        retention_warning = None
        try:
            _apply_backup_retention(backup_dir, settings.backup_retention)
        except Exception as e:
            retention_warning = str(e)
            safe_log(_logger, logging.WARNING, "Backup retention failed: %s", e)

        safe_log(_logger, logging.INFO, "Backup created: %s", backup_path.name)

        result = {
            "success": True,
            "path": str(backup_path),
            "filename": backup_path.name,
            "integrity": "ok",
            "foreign_keys": "ok",
        }
        if retention_warning:
            result["retention_warning"] = retention_warning
        return result

    except Exception as e:
        # Close connections before cleanup
        if dest_conn:
            try:
                dest_conn.close()
            except Exception:
                pass
            dest_conn = None
        # Clean up temp file
        try:
            if tmp_path.exists():
                tmp_path.unlink()
        except OSError:
            pass
        safe_log(_logger, logging.ERROR, "Backup failed: %s", e)
        return {"success": False, "error": str(e)}

    finally:
        if source_conn:
            source_conn.close()
        if dest_conn:
            dest_conn.close()


def create_backup() -> dict:
    """Create and verify an encrypted backup while serializing local DB access."""
    from leadlift.auth import authorize
    authorize("backup","database")
    with _DATABASE_LIFECYCLE_LOCK:
        return _create_backup_locked()


def _apply_backup_retention(backup_dir: Path, retention: int) -> None:
    """Remove old backups beyond retention limit."""
    if retention <= 0:
        return
    backups = sorted(
        backup_dir.glob("leadlift_backup_*.db"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    for old_backup in backups[retention:]:
        try:
            old_backup.unlink()
        except OSError:
            pass


def list_backups() -> list:
    """List available backup files for an authenticated operator."""
    from leadlift.auth import authorize
    authorize("read","backup")
    settings = get_settings()
    backup_dir = Path(settings.backup_dir)
    if not backup_dir.exists():
        return []
    backups = sorted(
        backup_dir.glob("leadlift_backup_*.db"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    result = []
    for b in backups:
        result.append({
            "filename": b.name,
            "path": str(b),
            "size_bytes": b.stat().st_size,
        })
    return result


def check_database_health() -> dict:
    """Perform an authenticated read-only health check on the database.

    Returns a dict with:
        - status: "healthy", "unhealthy", or "unable_to_check"
        - integrity: "ok" or error message
        - foreign_keys: "ok" or list of violations
        - schema_version: int or None
        - error: error message if unable to check
        - details: additional diagnostic information
    """
    from leadlift.auth import authorize
    authorize("read","database")
    settings = get_settings()
    db_path = Path(settings.database_path)

    result = {
        "status": "unable_to_check",
        "integrity": None,
        "foreign_keys": None,
        "schema_version": None,
        "error": None,
        "details": {},
    }

    # Check if database file exists
    if not db_path.exists():
        result["error"] = "Database file does not exist"
        return result

    conn = None
    try:
        conn = _connect_db(db_path)

        # Check integrity
        try:
            integrity_row = conn.execute("PRAGMA integrity_check").fetchone()
            integrity_result = integrity_row[0] if integrity_row else "unknown"
            result["integrity"] = integrity_result
        except sqlite3.Error as e:
            result["error"] = f"Integrity check failed: {e}"
            return result

        # Check foreign keys
        try:
            fk_violations = conn.execute("PRAGMA foreign_key_check").fetchall()
            result["foreign_keys"] = "ok" if len(fk_violations) == 0 else f"{len(fk_violations)} violations"
            result["details"]["fk_violations"] = [dict(r) for r in fk_violations] if fk_violations else []
        except sqlite3.Error as e:
            result["error"] = f"Foreign key check failed: {e}"
            return result

        # Check schema version
        try:
            row = conn.execute("SELECT version FROM schema_version WHERE id = 1").fetchone()
            result["schema_version"] = row["version"] if row else None
        except sqlite3.OperationalError:
            result["schema_version"] = None
            result["details"]["schema_version_error"] = "schema_version table not found"

        # Determine overall status
        if integrity_result == "ok" and len(fk_violations) == 0:
            result["status"] = "healthy"
        else:
            result["status"] = "unhealthy"

        return result

    except sqlite3.Error as e:
        result["error"] = f"Database connection failed: {e}"
        return result
    except Exception as e:
        result["error"] = f"Unexpected error: {e}"
        return result
    finally:
        if conn:
            try:
                conn.close()
            except Exception:
                pass

