import sqlite3
from pathlib import Path
import pytest
from leadlift.config import get_settings
from leadlift.db import _migrate_plaintext_db_if_needed, _connect_db


def test_non_sqlite_encrypted_file_is_never_migrated_or_overwritten(isolated_database):
    path=Path(get_settings().database_path)
    original=b"not a plaintext SQLite database; preserve me"
    path.write_bytes(original)
    previous_stage=path.with_name(path.name+".plaintext.bak")
    previous_stage.write_bytes(b"existing backup preserve")
    with pytest.raises(RuntimeError,match="refusing migration"):
        _migrate_plaintext_db_if_needed()
    assert path.read_bytes()==original
    assert previous_stage.read_bytes()==b"existing backup preserve"


def test_wrong_key_on_real_sqlcipher_file_never_triggers_plaintext_migration(isolated_database,monkeypatch):
    import leadlift.db as db
    path=Path(get_settings().database_path)
    conn=_connect_db(path)
    try:
        conn.execute("CREATE TABLE IF NOT EXISTS protected_marker(value TEXT)")
        conn.execute("INSERT INTO protected_marker VALUES('keep encrypted')")
        conn.commit()
    finally: conn.close()
    original=path.read_bytes()
    monkeypatch.setattr(db,"get_db_key",lambda:"f"*64)
    with pytest.raises(RuntimeError,match="configured key"):
        _migrate_plaintext_db_if_needed()
    assert path.read_bytes()==original
    assert not path.with_name(path.name+".plaintext.bak").exists()


def test_plaintext_migration_creates_encrypted_database_and_preserves_source(isolated_database):
    path=Path(get_settings().database_path)
    path.unlink()
    plain=sqlite3.connect(path)
    plain.execute("CREATE TABLE legacy_marker(value TEXT NOT NULL)")
    plain.execute("INSERT INTO legacy_marker VALUES('survives conversion')")
    plain.commit(); plain.close()
    _migrate_plaintext_db_if_needed()
    backup=path.with_name(path.name+".plaintext.bak")
    assert backup.exists()
    assert sqlite3.connect(backup).execute("SELECT value FROM legacy_marker").fetchone()[0]=="survives conversion"
    encrypted=_connect_db(path)
    try:
        assert encrypted.execute("SELECT value FROM legacy_marker").fetchone()[0]=="survives conversion"
    finally: encrypted.close()


def test_plaintext_migration_refuses_to_overwrite_existing_backup(isolated_database):
    path=Path(get_settings().database_path)
    path.unlink()
    plain=sqlite3.connect(path); plain.execute("CREATE TABLE legacy_marker(value TEXT)"); plain.commit(); plain.close()
    backup=path.with_name(path.name+".plaintext.bak"); backup.write_bytes(b"retain existing")
    with pytest.raises(RuntimeError,match="already exists"):
        _migrate_plaintext_db_if_needed()
    assert backup.read_bytes()==b"retain existing"
    assert sqlite3.connect(path).execute("SELECT name FROM sqlite_master WHERE name='legacy_marker'").fetchone()
