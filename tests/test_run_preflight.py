import pytest

from run import configured_listen_address


def test_launcher_defaults_to_loopback(monkeypatch):
    monkeypatch.delenv("LEADLIFT_SERVER_ADDRESS", raising=False)
    assert configured_listen_address() == "127.0.0.1"


def test_launcher_requires_explicit_all_interface_value(monkeypatch):
    monkeypatch.setenv("LEADLIFT_SERVER_ADDRESS", "0.0.0.0")
    assert configured_listen_address() == "0.0.0.0"
    monkeypatch.setenv("LEADLIFT_SERVER_ADDRESS", "192.168.1.5")
    with pytest.raises(ValueError):
        configured_listen_address()
