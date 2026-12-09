from unittest.mock import patch
from leadlift.key_management import (
    is_secure_backend,
    get_secure_backend,
    generate_db_key,
    get_db_key,
    InsecureKeyBackendError,
)


class WinVaultKeyring:
    __module__ = "keyring.backends.Windows"
    def get_password(self, service, username): return None
    def set_password(self, service, username, password): pass


def test_generate_db_key_length():
    key = generate_db_key()
    assert isinstance(key, str)
    assert len(key) == 64


def test_is_secure_backend_rejects_null():
    class NullBackend:
        pass
    assert not is_secure_backend(NullBackend())


def test_get_secure_backend_fails_closed():
    class BadBackend:
        pass
    with patch("leadlift.key_management.keyring.get_keyring", return_value=BadBackend()):
        try:
            get_secure_backend()
            assert False
        except InsecureKeyBackendError:
            pass


def test_secure_backend_must_match_current_platform():
    from leadlift.key_management import is_backend_for_platform
    backend = WinVaultKeyring()
    assert is_backend_for_platform(backend, "Windows")
    assert not is_backend_for_platform(backend, "Linux")


def test_get_secure_backend_rejects_native_backend_for_other_os():
    backend = WinVaultKeyring()
    with patch("leadlift.key_management.keyring.get_keyring", return_value=backend), \
         patch("leadlift.key_management.platform.system", return_value="Linux"):
        try:
            get_secure_backend()
            assert False, "Windows credential backend must not be accepted on Linux"
        except InsecureKeyBackendError:
            pass


def test_get_db_key_retrieves_existing():
    backend = WinVaultKeyring()
    backend.get_password = lambda service, name: "a" * 64
    with patch("leadlift.key_management.keyring.get_keyring", return_value=backend), \
         patch("leadlift.key_management.platform.system", return_value="Windows"), \
         patch.object(backend, "set_password", create=True) as set_mock:
        assert get_db_key() == "a" * 64
        set_mock.assert_not_called()


def test_get_db_key_generates_and_stores():
    backend = WinVaultKeyring()
    stored = {}
    backend.get_password = lambda service, name: stored.get((service, name))
    backend.set_password = lambda service, name, password: stored.__setitem__((service, name), password)
    with patch("leadlift.key_management.keyring.get_keyring", return_value=backend), \
         patch("leadlift.key_management.platform.system", return_value="Windows"):
        key = get_db_key()
        assert len(key) == 64
        assert stored[("LEADLIFT_DB", "database_encryption_key")] == key
        assert get_db_key() == key



def test_get_db_key_rejects_non_hex_material():
    import pytest
    backend = WinVaultKeyring()
    backend.get_password = lambda service, name: "z" * 64
    with patch("leadlift.key_management.keyring.get_keyring", return_value=backend), \
         patch("leadlift.key_management.platform.system", return_value="Windows"):
        with pytest.raises(RuntimeError, match="unavailable"):
            get_db_key()
