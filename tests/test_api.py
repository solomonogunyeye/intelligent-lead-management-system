from __future__ import annotations

import hashlib
import json
import time
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import Mock

import pytest

from leadlift import api, auth


def _record(token: str, *, scopes=("read",), expires=None):
    return json.dumps({"digest": hashlib.sha256(token.encode()).hexdigest(),
                       "scopes": list(scopes), "issued_at": int(time.time()) - 2,
                       "expires_at": expires if expires is not None else int(time.time()) + 3600})


def _store(monkeypatch, token: str, *, scopes=("read",), expires=None):
    record = _record(token, scopes=scopes, expires=expires)
    store = Mock(get_password=lambda service, key: record if key == api.API_TOKEN_KEY else None)
    monkeypatch.setattr(api.auth, "get_credential_store", lambda: store)
    monkeypatch.setattr(api.auth, "get_stored_username", lambda: "operator")
    return store


def test_token_is_hashed_expiring_and_rotation_invalidates_previous(monkeypatch):
    store = Mock()
    values = {
        (auth.KEY_SERVICE, auth.KEY_NAME): "test-argon2-verifier",
        (auth.KEY_SERVICE, auth.USER_NAME_KEY): "operator",
    }
    store.get_password.side_effect = lambda service, key: values.get((service, key))
    store.set_password.side_effect = lambda service, key, value: values.__setitem__((service, key), value)
    store.delete_password.side_effect = lambda service, key: values.pop((service, key), None)
    monkeypatch.setattr(api.auth, "get_credential_store", lambda: store)
    old = api.provision_token(("read",))
    old_record = json.loads(values[(api.API_TOKEN_SERVICE, api.API_TOKEN_KEY)])
    assert old.startswith("ll_") and old not in values.values()
    assert old_record["digest"] == hashlib.sha256(old.encode()).hexdigest()
    assert old_record["expires_at"] > old_record["issued_at"]
    with pytest.raises(RuntimeError, match="already exists"):
        api.provision_token(("read", "write"))
    new = api.rotate_token(("read", "write"))
    assert new != old
    assert api._verified_record(old) is None
    assert api._verified_record(new)["scopes"] == ["read", "write"]
    rotated = api.rotate_token()
    assert api._verified_record(new) is None
    assert api._verified_record(rotated)["scopes"] == ["read", "write"]
    assert api.revoke_token() is True
    assert api._verified_record(rotated) is None


def test_expired_malformed_and_revoked_credentials_are_rejected(monkeypatch):
    token = "ll_test_expiring_credential"
    _store(monkeypatch, token, expires=int(time.time()) - 1)
    assert api._verified_record(token) is None
    store = Mock(get_password=lambda *_: "{not-json")
    monkeypatch.setattr(api.auth, "get_credential_store", lambda: store)
    assert api._verified_record(token) is None
    monkeypatch.setattr(api.auth, "get_credential_store", lambda: Mock(get_password=lambda *_: None))
    assert api._verified_record(token) is None
    assert api._verified_record("malformed") is None


def test_api_principal_is_not_a_browser_session_or_vice_versa(monkeypatch):
    token = "ll_isolated_api_credential"
    _store(monkeypatch, token)
    state = {}
    monkeypatch.setattr(auth, "_state", lambda: state)
    monkeypatch.setattr(auth, "authenticate", lambda username, password: username == "operator" and password == "browser-password")
    monkeypatch.setattr(auth, "get_stored_password_hash", lambda: "stable-test-verifier")
    auth._ACTIVE_SESSIONS.clear()
    auth._LOGIN_FAILURES.clear()
    auth._LOGIN_GLOBAL_FAILURES.clear()
    assert auth.login("operator", "browser-password")
    assert auth.login("operator", token) is False
    assert auth.is_authenticated()
    # A valid Streamlit session alone is not bearer authentication.
    with pytest.raises(PermissionError):
        api.authorize_request("read", "workspace")

    with api._authenticated_request(token) as accepted:
        assert accepted
        assert auth.current_user() == "operator"
        assert auth.is_authenticated() is False
    # API cleanup does not revoke/alter the independent browser session.
    assert auth.is_authenticated()
    auth.logout()
    auth._LOGIN_FAILURES.clear()
    auth._LOGIN_GLOBAL_FAILURES.clear()


def test_context_isolation_and_failed_verification_clears_identity(monkeypatch):
    token = "ll_context_isolation_credential"
    _store(monkeypatch, token)
    with api._authenticated_request(token) as accepted:
        assert accepted
        with ThreadPoolExecutor(max_workers=1) as pool:
            assert pool.submit(lambda: api._API_PRINCIPAL.get()).result() is None
            with pytest.raises(PermissionError):
                pool.submit(api.authorize_request, "read", "workspace").result()
    with api._authenticated_request("ll_invalid_but_long-enough-token") as accepted:
        assert not accepted
        assert api._API_PRINCIPAL.get() is None
        assert api._API_SCOPES.get() == frozenset()
        with pytest.raises(PermissionError):
            api.authorize_request("read", "workspace")
    with api._authenticated_request(token):
        assert api._API_PRINCIPAL.get() == "operator"
        with api._authenticated_request("ll_invalid_nested_credential") as accepted:
            assert not accepted
        assert api._API_PRINCIPAL.get() is None
        with pytest.raises(PermissionError):
            api.authorize_request("read", "workspace")
    assert api._API_PRINCIPAL.get() is None


def test_token_scopes_enforced_for_each_operation_and_service_calls(monkeypatch):
    token = "ll_read_only_credential_x"
    _store(monkeypatch, token, scopes=("read",))
    from leadlift.models import Inquiry
    from leadlift.repository import InquiryRepository
    inquiry = Inquiry(original_text="example lead")
    with api._authenticated_request(token) as accepted:
        assert accepted
        assert api.authorize_request("read", "workspace") == "operator"
        assert auth.authorize("database.access", "workspace") == "operator"
        with pytest.raises(PermissionError):
            api.authorize_request("write", "inquiry", "lead-1")
        with pytest.raises(PermissionError):
            api.authorize_request("export", "export")
        with pytest.raises(PermissionError):
            InquiryRepository().save(inquiry)


def test_write_capability_cannot_be_reused_inside_read_operation(monkeypatch):
    token = "ll_full_scopes_read_operation"
    _store(monkeypatch, token, scopes=("read", "write", "import", "export"))
    from leadlift.models import Inquiry
    from leadlift.repository import InquiryRepository
    with api._authenticated_request(token):
        api.authorize_request("read", "workspace")
        with pytest.raises(PermissionError):
            InquiryRepository().update(Inquiry(original_text="test"))


def test_api_database_scopes_enforce_read_only_and_close_connections(monkeypatch):
    token = "ll_read_db_scope_token_x"
    _store(monkeypatch, token, scopes=("read", "write", "export"))
    import leadlift.db as db

    for operation in ("read", "export"):
        conn = Mock()
        monkeypatch.setattr(db, "_open_connection", lambda: conn)
        with api._authenticated_request(token):
            api.authorize_request(operation, "workspace")
            with db._database_scope(authenticated=True) as scoped:
                assert scoped is conn
        conn.execute.assert_called_once_with("PRAGMA query_only = ON")
        conn.close.assert_called_once_with()

    conn = Mock()
    monkeypatch.setattr(db, "_open_connection", lambda: conn)
    with api._authenticated_request(token):
        api.authorize_request("write", "workspace")
        with db._database_scope(authenticated=True) as scoped:
            assert scoped is conn
    conn.execute.assert_not_called()
    conn.close.assert_called_once_with()


def test_api_schema_bounds_and_rejects_invalid_email():
    api._validate_inquiry_payload({"original_text": "A" * 50000, "customer_email": "a@example.com"})
    with pytest.raises(ValueError):
        api._validate_inquiry_payload({"original_text": "lead", "customer_email": "not-an-email"})
    with pytest.raises(ValueError):
        api._validate_inquiry_payload({"original_text": "x" * 50001})


def test_api_server_refuses_non_loopback_hosts():
    with pytest.raises(ValueError, match="loopback"):
        api.serve("0.0.0.0")
    with pytest.raises(ValueError, match="loopback"):
        api.serve("192.0.2.1")


def test_http_authorized_and_unauthorized_read_routes(monkeypatch):
    from http.server import ThreadingHTTPServer
    from threading import Thread
    from urllib.error import HTTPError
    from urllib.request import Request, urlopen

    token = "ll_test_authorized_http_token"
    credential_store = _store(monkeypatch, token)
    repository = Mock()
    repository.get_all.return_value = []
    monkeypatch.setattr("leadlift.repository.get_repository", lambda: repository)
    server = ThreadingHTTPServer(("127.0.0.1", 0), api._Handler)
    server.daemon_threads = True
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base = f"http://127.0.0.1:{server.server_address[1]}"
    try:
        request = Request(base + "/api/v1/inquiries?limit=10", headers={"Authorization": f"Bearer {token}"})
        with urlopen(request) as response:
            payload = json.loads(response.read())
            assert response.status == 200
            assert payload["pagination"]["returned"] == 0
        # Revocation is checked afresh for the next HTTP request.
        credential_store.get_password = Mock(return_value=None)
        with pytest.raises(HTTPError) as error:
            urlopen(request)
        assert error.value.code == 401
        with pytest.raises(HTTPError) as error:
            urlopen(base + "/api/v1/inquiries")
        assert error.value.code == 401
        error_body = json.loads(error.value.read())
        assert error_body == {"error": {"code": "unauthorized", "message": "Valid API bearer token required"}}
        with pytest.raises(HTTPError) as error:
            urlopen(base + "/api/v1/not-real")
        assert error.value.code == 401
    finally:
        server.shutdown()
        server.server_close()
        thread.join(timeout=2)
