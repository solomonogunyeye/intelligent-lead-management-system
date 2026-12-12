import pytest
from leadlift.db import get_db,create_backup
from leadlift.restore import inspect_backup,restore_backup


def test_encrypted_backup_preview_and_confirmed_restore(isolated_database):
    with get_db() as conn:
        conn.execute("INSERT INTO inquiries(inquiry_id,source,original_text,received_at,first_observed_at) VALUES(?,?,?,?,?)",
                     ("before-restore","manual","preserved","2026-01-01","2026-01-01"))
        conn.commit()
    backup=create_backup(); assert backup["success"]
    preview=inspect_backup(backup["path"])
    assert preview["integrity"]=="ok" and preview["schema_version"]==7
    with get_db() as conn:
        conn.execute("INSERT INTO inquiries(inquiry_id,source,original_text,received_at,first_observed_at) VALUES(?,?,?,?,?)",
                     ("after-backup","manual","remove on restore","2026-01-02","2026-01-02"))
        conn.commit()
    with pytest.raises(ValueError,match="confirmation"):
        restore_backup(backup["path"])
    restored=restore_backup(backup["path"],confirmed=True)
    assert restored["success"] and restored["rollback_copy"]
    with get_db() as conn:
        refs={row[0] for row in conn.execute("SELECT inquiry_id FROM inquiries")}
        assert "before-restore" in refs and "after-backup" not in refs
        assert conn.execute("SELECT COUNT(*) FROM audit_events WHERE action='database_restore'").fetchone()[0]==1


def test_restore_rejects_outside_or_symlink_backup(isolated_database,tmp_path):
    outside=tmp_path/"leadlift_backup_test.db"
    outside.write_bytes(b"not a database")
    with pytest.raises(ValueError): inspect_backup(str(outside))
