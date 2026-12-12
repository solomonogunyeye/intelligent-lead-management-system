from __future__ import annotations

import secrets
import platform
from typing import Any

import keyring

KEY_SERVICE = "LEADLIFT_DB"
KEY_NAME = "database_encryption_key"
BACKUP_KEY_SERVICE = "LEADLIFT_BACKUP"
BACKUP_KEY_NAME = "backup_encryption_key"
_INSECURE_BACKEND_MARKERS = ("Null", "Plaintext", "Fail", "Chainer", "Uncrypted")
_SECURE_BACKEND_MARKERS = ("WinVault", "Keyring", "SecretService", "KWallet", "Keychain", "MacOS")


class InsecureKeyBackendError(RuntimeError):
    """Raised when no secure key storage backend is available."""


def _backend_name(backend: Any) -> str:
    return type(backend).__name__


def is_secure_backend(backend: Any) -> bool:
    """Allow only explicit OS keyring backends, never generic plugin type names."""
    if backend is None:
        return False
    cls=type(backend)
    name=cls.__name__
    module=cls.__module__
    if any(marker in name for marker in _INSECURE_BACKEND_MARKERS):
        return False
    trusted={
        ("keyring.backends.Windows","WinVaultKeyring"),
        ("keyring.backends.macOS","Keyring"),
        ("keyring.backends.SecretService","Keyring"),
        ("keyring.backends.libsecret","Keyring"),
        ("keyring.backends.kwallet","DBusKeyring"),
        ("keyring.backends.kwallet","DBusKeyringKWallet4"),
    }
    return (module,name) in trusted


def is_backend_for_platform(backend: Any, system: str | None = None) -> bool:
    """Require the native credential-store backend family for this OS."""
    if not is_secure_backend(backend):
        return False
    system = system or platform.system()
    identity = (type(backend).__module__, type(backend).__name__)
    accepted = {
        "Windows": {("keyring.backends.Windows", "WinVaultKeyring")},
        "Darwin": {("keyring.backends.macOS", "Keyring")},
        "Linux": {
            ("keyring.backends.SecretService", "Keyring"),
            ("keyring.backends.libsecret", "Keyring"),
            ("keyring.backends.kwallet", "DBusKeyring"),
            ("keyring.backends.kwallet", "DBusKeyringKWallet4"),
        },
    }
    return identity in accepted.get(system, set())


def get_secure_backend():
    try:
        backend = keyring.get_keyring()
    except Exception as exc:
        raise InsecureKeyBackendError("Secure key storage is unavailable") from exc
    if not is_backend_for_platform(backend):
        raise InsecureKeyBackendError("A native secure keyring backend for this operating system is unavailable")
    return backend


def generate_db_key() -> str:
    return secrets.token_hex(32)


def _get_or_create_key(service: str,name: str,label: str) -> str:
    backend=get_secure_backend()
    try: key=backend.get_password(service,name)
    except Exception as exc: raise RuntimeError(f"{label} is unavailable") from exc
    if key is None:
        key=generate_db_key()
        try:
            backend.set_password(service,name,key)
            if backend.get_password(service,name)!=key:
                raise RuntimeError("Key storage verification failed")
        except Exception as exc: raise RuntimeError(f"{label} could not be stored") from exc
    if not isinstance(key,str) or len(key)!=64:
        raise RuntimeError(f"{label} is unavailable")
    try:
        if len(bytes.fromhex(key))!=32: raise ValueError("Invalid key length")
    except ValueError as exc: raise RuntimeError(f"{label} is unavailable") from exc
    return key


def get_db_key() -> str:
    return _get_or_create_key(KEY_SERVICE,KEY_NAME,"Database encryption key")


def get_backup_key() -> str:
    """Return a separately stored OS keyring key for SQLCipher backups."""
    return _get_or_create_key(BACKUP_KEY_SERVICE,BACKUP_KEY_NAME,"Backup encryption key")
