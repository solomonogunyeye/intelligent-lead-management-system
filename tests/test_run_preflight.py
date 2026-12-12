import pytest

from run import configured_listen_address


def test_launcher_defaults_to_loopback(monkeypatch):
    monkeypatch.delenv("LEADLIFT_SERVER_ADDRESS", raising=False)
    assert configured_listen_address() == "127.0.0.1"


def test_launcher_rejects_non_loopback_bind_addresses(monkeypatch):
    for address in ("0.0.0.0", "192.168.1.5", "::"):
        monkeypatch.setenv("LEADLIFT_SERVER_ADDRESS", address)
        with pytest.raises(ValueError, match="loopback-only"):
            configured_listen_address()
