import time
from unittest.mock import patch
import pytest
from leadlift import auth
from leadlift.db import get_db,get_connection


def test_single_operator_credentials_stored_in_keyring_and_verified(monkeypatch):
    monkeypatch.delenv("LEADLIFT_TESTING",raising=False)
    auth.create_initial_user("operator","correct horse battery staple")
    assert auth.authenticate("operator","correct horse battery staple")
    assert not auth.authenticate("intruder","correct horse battery staple")
    assert not auth.authenticate("operator","wrong")
    with pytest.raises(RuntimeError,match="already exists"):
        auth.create_initial_user("another","a sufficiently long password")


def test_password_rotation_requires_current_credential_and_revokes_old_password(monkeypatch):
    monkeypatch.delenv("LEADLIFT_TESTING",raising=False)
    auth.create_initial_user("operator","original long password")
    old_hash=auth.get_stored_password_hash()
    with pytest.raises(PermissionError): auth.rotate_password("wrong","replacement long password")
    auth.rotate_password("original long password","replacement long password")
    assert auth.get_stored_password_hash()!=old_hash
    assert not auth.authenticate("operator","original long password")
    assert auth.authenticate("operator","replacement long password")


def test_password_policy_and_fail_closed_keyring(monkeypatch):
    monkeypatch.delenv("LEADLIFT_TESTING",raising=False)
    with pytest.raises(ValueError): auth.create_initial_user("op","short")
    with patch("leadlift.auth.get_credential_store",side_effect=RuntimeError("not available")):
        with pytest.raises(RuntimeError): auth.create_initial_user("operator","a very long password")


def test_login_throttles_repeated_failures(monkeypatch):
    from unittest.mock import Mock
    monkeypatch.delenv("LEADLIFT_TESTING",raising=False)
    auth._LOGIN_FAILURES.clear()
    check=Mock(return_value=False)
    monkeypatch.setattr(auth,"authenticate",check)
    for _ in range(auth._LOGIN_MAX_FAILURES+1): assert not auth.login("operator","incorrect")
    assert check.call_count==auth._LOGIN_MAX_FAILURES
    auth._LOGIN_FAILURES.clear()
    auth._LOGIN_GLOBAL_FAILURES.clear()


def test_session_expiry_and_password_rotation_revoke(monkeypatch):
    monkeypatch.delenv("LEADLIFT_TESTING",raising=False)
    state={}
    monkeypatch.setattr(auth,"_state",lambda:state)
    monkeypatch.setattr(auth,"authenticate",lambda u,p: u=="operator" and p=="password")
    monkeypatch.setattr(auth,"get_stored_password_hash",lambda:"argon-hash-one")
    assert auth.login("operator","password")
    auth.require_auth()
    assert auth.current_user()=="operator"
    state["leadlift_last_seen"]=time.time()-auth.SESSION_IDLE_SECONDS-1
    with pytest.raises(PermissionError): auth.authorize("read","inquiry","r-1")
    assert "leadlift_session_id" not in state
    assert auth.login("operator","password")
    monkeypatch.setattr(auth,"get_stored_password_hash",lambda:"argon-hash-two")
    with pytest.raises(PermissionError): auth.authorize("write","customer","r-2")


def test_database_service_boundary_rejects_unauthenticated_calls(isolated_database,monkeypatch):
    monkeypatch.delenv("LEADLIFT_TESTING",raising=False)
    monkeypatch.setattr(auth,"_session_is_valid",lambda touch=True:False)
    with pytest.raises(PermissionError,match="Authentication required"):
        with get_db(): pass
    with pytest.raises(PermissionError,match="Authentication required"):
        get_connection()


def test_authorization_rejects_unknown_operation(monkeypatch):
    monkeypatch.setenv("LEADLIFT_TESTING","1")
    with pytest.raises(PermissionError): auth.authorize("root-shell","database","x")
    with pytest.raises(PermissionError): auth.authorize("read","inquiry")
