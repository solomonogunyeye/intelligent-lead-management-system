# Key management and encryption

## Contract and threat model

Database keys, backup keys and administrator password verifiers are stored separately in the operating-system credential service. LEADLIFT accepts only explicit OS keyring backend module/class pairs in `leadlift.key_management`; a generic, fail, null or plaintext backend is rejected. The local administrator has access to every record. Encryption at rest does not protect data from a malicious process running with the same OS account's authority, an unlocked user session, memory inspection, or an attacker who can read exported plaintext data.

The application must never fall back to plaintext SQLite. Missing or malformed key material is an error. In particular, an encrypted database that cannot be opened must not be treated as a legacy plaintext database unless its SQLite plaintext header is independently confirmed by the guarded migration path.

## Current key identifiers

- Database SQLCipher key: service `LEADLIFT_DB`, entry `database_encryption_key`.
- Backup SQLCipher key: service `LEADLIFT_BACKUP`, entry `backup_encryption_key`.
- Administrator verifier and username: service `LEADLIFT_AUTH`.

Key values are random 32-byte hex strings and are not intentionally written to config, database metadata or application logs. Backup encryption uses its own key; losing that key makes those backup files unreadable even if the live database key remains available. Retain keys through the OS credential store backup/recovery policy; backup files alone are not sufficient recovery material.

## Platform integration and verification

Current code delegates to the `keyring` package and enforces backend allowlisting; it does not yet provide a bespoke per-platform adapter implementation. Candidate backends are Windows Credential Manager, macOS Keychain and Linux Secret Service. Their availability, persistence, unlock prompts, permission behavior and restart lifecycle must be proven independently on each claimed platform. A keyring package being installed does not prove that its service is running.

`python run.py preflight` performs a random, temporary keyring write/read/delete round trip and validates any present DB key. It does not create a persistent DB key. First-run encrypted initialization creates the persistent key through `get_db_key()` after preflight. If an existing DB has no stored key, preflight reports UNSAFE and startup must not replace it.

## Key rotation and recovery status

Administrator password rotation is available. Database encryption-key rotation is not implemented as a supported CLI workflow. Do not replace the database key by deleting a keyring entry. A safe future rotation requires a separately verified encrypted export under the new key, integrity validation, atomic replacement, rollback and old-key retirement. Platform keyring recovery and cross-device restore require operator-managed secure key transfer and are not proven by unit-test doubles.
