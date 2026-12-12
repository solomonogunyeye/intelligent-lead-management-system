from types import SimpleNamespace
from unittest.mock import patch

from leadlift.preflight import (
    Check,
    CheckState,
    PreflightReport,
    _browser_check,
    _database_key_state,
    _existing_database_check,
    _keyring_check,
    _python_check,
    _sqlcipher_check,
    _stdlib_check,
    _test_override_check,
)


def test_report_aggregates_unsafe_and_blocked_states():
    report = PreflightReport((
        Check("optional", CheckState.LIMITED, "not installed"),
        Check("critical", CheckState.BLOCKED, "not ready"),
    ))
    assert report.state is CheckState.BLOCKED
    assert not report.ready

    unsafe = PreflightReport((Check("database", CheckState.UNSAFE, "key missing"),))
    assert unsafe.state is CheckState.UNSAFE
    assert not unsafe.ready


def test_python_check_rejects_old_runtime(monkeypatch):
    import leadlift.preflight as preflight
    monkeypatch.setattr(preflight.sys, "version_info", (3, 11, 2))
    result = _python_check()
    assert result.state is CheckState.BLOCKED
    assert "3.11.2" in result.detail


def test_stdlib_check_names_missing_modules_without_raw_traceback(monkeypatch):
    import importlib
    original = importlib.import_module

    def import_module(name):
        if name == "ssl":
            raise ImportError("sensitive low-level details")
        return original(name)

    monkeypatch.setattr(importlib, "import_module", import_module)
    result = _stdlib_check()
    assert result.state is CheckState.BLOCKED
    assert "ssl" in result.detail
    assert "sensitive" not in result.detail


def test_test_override_is_unsafe_outside_production(monkeypatch):
    monkeypatch.setenv("LEADLIFT_TESTING", "1")
    assert _test_override_check().state is CheckState.UNSAFE


def test_required_browser_preflight_blocks_when_chromium_cannot_launch():
    with patch("playwright.sync_api.sync_playwright", side_effect=RuntimeError("browser unavailable")):
        result = _browser_check()
    assert result.state is CheckState.BLOCKED


def test_sqlcipher_preflight_runs_real_encrypted_roundtrip():
    result = _sqlcipher_check()
    assert result.state is CheckState.READY, result.detail


def test_keyring_preflight_roundtrip_and_cleanup():
    class SecretServiceProbe:
        __module__ = "keyring.backends.SecretService"
        def __init__(self): self.items = {}
        def get_password(self, service, name): return self.items.get((service, name))
        def set_password(self, service, name, value): self.items[(service, name)] = value
        def delete_password(self, service, name): del self.items[(service, name)]

    backend = SecretServiceProbe()
    with patch("leadlift.key_management.get_secure_backend", return_value=backend):
        result = _keyring_check()
    assert result.state is CheckState.READY
    assert backend.items == {}


def test_existing_database_without_key_is_unsafe_and_does_not_create_key(tmp_path):
    database = tmp_path / "existing.db"
    database.write_bytes(b"ciphertext")
    backend = SimpleNamespace(get_password=lambda service, name: None)
    settings = SimpleNamespace(database_path=str(database))
    with patch("leadlift.config.get_settings", return_value=settings), \
         patch("leadlift.key_management.get_secure_backend", return_value=backend):
        result = _database_key_state()
    assert result.state is CheckState.UNSAFE
    assert "refusing automatic reinitialization" in result.detail


def test_legacy_sqlite_file_is_only_a_limited_migration_candidate(tmp_path):
    import sqlite3
    database = tmp_path / "legacy.db"
    connection = sqlite3.connect(database)
    connection.execute("CREATE TABLE sample (value TEXT)")
    connection.commit()
    connection.close()
    backend = SimpleNamespace(get_password=lambda service, name: None)
    settings = SimpleNamespace(database_path=str(database))
    with patch("leadlift.config.get_settings", return_value=settings), \
         patch("leadlift.key_management.get_secure_backend", return_value=backend):
        assert _database_key_state().state is CheckState.LIMITED
        assert _existing_database_check().state is CheckState.LIMITED


def test_existing_encrypted_database_without_key_is_unsafe(tmp_path):
    import sqlcipher3.dbapi2 as sqlcipher
    database = tmp_path / "encrypted.db"
    connection = sqlcipher.connect(str(database))
    connection.execute('PRAGMA key = "x\'{}\'"'.format("a" * 64))
    connection.execute("CREATE TABLE sample (value INTEGER)")
    connection.commit()
    connection.close()
    backend = SimpleNamespace(get_password=lambda service, name: None)
    settings = SimpleNamespace(database_path=str(database))
    with patch("leadlift.config.get_settings", return_value=settings), \
         patch("leadlift.key_management.get_secure_backend", return_value=backend):
        result = _existing_database_check()
    assert result.state is CheckState.UNSAFE
    assert "refusing automatic reinitialization" in result.detail


def test_existing_encrypted_database_with_key_is_checked_read_only(tmp_path):
    import sqlcipher3.dbapi2 as sqlcipher
    database = tmp_path / "encrypted.db"
    key = "b" * 64
    connection = sqlcipher.connect(str(database))
    connection.execute(f'PRAGMA key = "x\'{key}\'"')
    connection.execute("CREATE TABLE sample (value INTEGER)")
    connection.commit()
    connection.close()
    backend = SimpleNamespace(get_password=lambda service, name: key)
    settings = SimpleNamespace(database_path=str(database))
    with patch("leadlift.config.get_settings", return_value=settings), \
         patch("leadlift.key_management.get_secure_backend", return_value=backend):
        result = _existing_database_check()
    assert result.state is CheckState.READY, result.detail
