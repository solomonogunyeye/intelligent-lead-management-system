# Database lifecycle and recovery

## Storage and initialization

The database is opened through SQLCipher using the keyring-held database key. Schema initialization and migrations use a private system scope; request-level DB scopes require an authenticated principal. Migrations are versioned, with schema version 7 adding audit actor identity. The legacy conversion path requires the SQLite plaintext signature, validates integrity, stages an encrypted copy, verifies it, preserves the source as `.plaintext.bak`, and refuses to overwrite an existing migration backup.

`python run.py init-db` is the explicit initialization/migration entry point. The launcher preflight verifies runtime imports, an encrypted temporary SQLCipher round trip, data-directory writability and OS keyring operation before it calls DB initialization. A failed key lookup must leave existing data intact.

## Backup

The application creates SQLCipher online backups using a distinct keyring backup key. The restore flow checks regular-file/path rules, decryptability, integrity, foreign keys and schema compatibility before restoring through staging and rollback safeguards. Restore requires explicit confirmation and authorization. The backup directory is treated as sensitive local data; backups are not self-contained key recovery packages.

## Recovery runbook

1. Stop every LEADLIFT process using the database.
2. Preserve the existing database, WAL/SHM sidecars, encrypted backups and the OS keyring entries; do not delete or rename them during diagnosis.
3. Verify the correct OS account/keyring service is unlocked and that both database and backup entries are retrievable.
4. Run `python run.py preflight`; resolve BLOCKED/UNSAFE results before any write operation.
5. Use the application backup inspection workflow to validate a candidate backup, then restore only into a controlled test environment first.
6. Verify SQLCipher integrity, foreign keys, schema version and expected controlled record counts before returning to service.

A lost encryption key cannot be reconstructed from ciphertext. Database key rotation is not currently supported as an operational procedure. Never initialize a replacement database over an unreadable existing file.

## Remaining lifecycle limits

The database lifecycle lock is process-local. Concurrent independent application processes are not coordinated; stop other instances before backup/restore. A clean real-keyring recovery drill and extracted archive recovery test remain release blockers.
