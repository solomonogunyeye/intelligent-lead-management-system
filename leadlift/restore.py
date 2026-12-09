"""Controlled encrypted SQLCipher backup inspection and restoration."""
from __future__ import annotations
import os, tempfile, uuid
from datetime import datetime,timezone
from pathlib import Path
from leadlift.db import (_DATABASE_LIFECYCLE_LOCK,_connect_db,_connect_backup_db,_run_migrations,
                         _get_schema_version_from_conn,SCHEMA_VERSION)
from leadlift.config import get_settings
from leadlift.key_management import get_db_key
from leadlift.logging_config import get_logger

_logger=get_logger("restore")


def inspect_backup(path: str) -> dict:
    """Verify SQLCipher key, page integrity, foreign keys and migration compatibility."""
    from leadlift.auth import authorize
    authorize("read","backup",Path(path).name)
    settings=get_settings(); source=Path(path)
    expected=Path(settings.backup_dir).resolve()
    if source.is_symlink() or source.parent.resolve()!=expected or not source.name.startswith("leadlift_backup_") or source.suffix!=".db" or not source.is_file():
        raise ValueError("Select a regular LEADLIFT backup from the configured backup directory")
    conn=_connect_backup_db(source)
    try:
        integrity=conn.execute("PRAGMA integrity_check").fetchone()[0]
        foreign=conn.execute("PRAGMA foreign_key_check").fetchall()
        version=_get_schema_version_from_conn(conn)
        if integrity!="ok" or foreign:
            raise ValueError("Backup failed integrity or foreign-key verification")
        if version<1 or version>SCHEMA_VERSION:
            raise ValueError("Backup schema version is unsupported")
        return {"filename":source.name,"schema_version":version,"integrity":integrity,
                "foreign_key_violations":len(foreign),"size_bytes":source.stat().st_size}
    finally:
        conn.close()


def restore_backup(path: str, *, confirmed: bool=False) -> dict:
    """Restore an authorized encrypted backup using verified staging and atomic replacement.

    The previous target file is retained as a timestamped encrypted rollback copy.
    Application connections in this process are serialized for the operation.
    Stop any other LEADLIFT processes before running a restore.
    """
    if confirmed is not True:
        raise ValueError("Explicit restore confirmation is required")
    settings=get_settings(); target=Path(settings.database_path).resolve()
    from leadlift.auth import authorize
    authorize("restore","database",target.name)
    backup=Path(path)
    if backup.is_symlink() or backup.parent.resolve()!=Path(settings.backup_dir).resolve() or not backup.name.startswith("leadlift_backup_") or backup.suffix!=".db" or not backup.is_file():
        raise ValueError("Select a regular LEADLIFT backup from the configured backup directory")
    target.parent.mkdir(parents=True,exist_ok=True)
    info=inspect_backup(str(backup))
    fd,staging_name=tempfile.mkstemp(prefix=".leadlift-restore-",suffix=".db",dir=target.parent)
    os.close(fd); staging=Path(staging_name); staging.unlink()
    rollback=None
    try:
        with _DATABASE_LIFECYCLE_LOCK:
            source=_connect_backup_db(backup)
            destination=None
            try:
                destination=_connect_db(staging)
                source.backup(destination)
                destination.execute("PRAGMA foreign_keys=ON")
                _run_migrations(destination)
                if destination.execute("PRAGMA integrity_check").fetchone()[0]!="ok":
                    raise RuntimeError("Staged restore failed integrity verification")
                fk=destination.execute("PRAGMA foreign_key_check").fetchall()
                if fk:
                    raise RuntimeError("Staged restore failed foreign-key verification")
                destination.commit()
            finally:
                source.close()
                if destination: destination.close()
            os.chmod(staging,0o600)
            # Ensure any existing target has no uncheckpointed WAL before replacement.
            if target.exists():
                current=_connect_db(target)
                try:
                    checkpoint=current.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
                    if checkpoint and checkpoint[0]:
                        raise RuntimeError("Database is busy; close other LEADLIFT processes before restore")
                finally: current.close()
            for sidecar in (Path(str(target)+"-wal"),Path(str(target)+"-shm"),Path(str(target)+"-journal")):
                if sidecar.exists() and sidecar.stat().st_size:
                    raise RuntimeError("Database sidecar is not empty; stop other database users before restore")
            timestamp=datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
            if target.exists():
                rollback=target.with_name(f"{target.name}.pre-restore-{timestamp}")
                if rollback.exists(): raise RuntimeError("Restore rollback filename already exists")
                os.replace(target,rollback)
            try:
                os.replace(staging,target)
            except Exception:
                if rollback and rollback.exists(): os.replace(rollback,target)
                raise
            os.chmod(target,0o600)
            # Record the sensitive operation in the restored database.
            try:
                audit=_connect_db(target)
                try:
                    audit.execute("INSERT INTO audit_events(event_id,action,entity_type,entity_id,details_json) VALUES(?,?,?,?,?)",
                        (str(uuid.uuid4()),"database_restore","database",target.name,
                         __import__("json").dumps({"backup":info["filename"],"schema_version":info["schema_version"]})))
                    audit.commit()
                finally: audit.close()
            except Exception:
                _logger.exception("Restore completed but its audit event could not be written")
            return {"success":True,"backup":info["filename"],"schema_version":SCHEMA_VERSION,
                    "rollback_copy":rollback.name if rollback else None}
    finally:
        staging.unlink(missing_ok=True)
