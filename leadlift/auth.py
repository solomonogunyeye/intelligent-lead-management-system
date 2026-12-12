"""Single-operator authentication and authorization for local LEADLIFT.

The credential verifier lives only in the OS keyring. The Streamlit session is
server-side and has idle/absolute expiry; all database scopes validate it again.
This is not a multi-user/tenant system: the only provisioned principal is the
local administrator, who has access to every local record.
"""
from __future__ import annotations
import hashlib
import hmac
import math
import secrets
import time
import threading
from contextvars import ContextVar
from typing import Any, Optional
import argon2
from argon2.exceptions import VerifyMismatchError

KEY_SERVICE="LEADLIFT_AUTH"
KEY_NAME="admin_password_hash"
USER_NAME_KEY="admin_username"
SESSION_IDLE_SECONDS=30*60
SESSION_ABSOLUTE_SECONDS=8*60*60
_TEST_PRINCIPAL="test-admin"
# Test identity is available only through explicit in-process fixture injection.
# No environment variable or pytest marker can activate it in a production run.
_TEST_PRINCIPAL_CONTEXT: ContextVar[Optional[str]] = ContextVar("leadlift_test_principal", default=None)
_LOGIN_FAILURES: dict[str,list[float]]={}
_LOGIN_GLOBAL_FAILURES: list[float]=[]
_LOGIN_LOCK=threading.Lock()
_ACTIVE_SESSIONS: dict[str, tuple[str, str, float]] = {}
_SESSION_LOCK=threading.Lock()
_LOGIN_WINDOW_SECONDS=15*60
_LOGIN_MAX_FAILURES=5
_LOGIN_GLOBAL_MAX_FAILURES=25
# Dummy Argon2id verifier keeps unknown-user and wrong-password paths similar.
_DUMMY_PASSWORD_HASH=argon2.PasswordHasher().hash(secrets.token_urlsafe(32))


def hash_password(password: str) -> str:
    return argon2.PasswordHasher().hash(password)


def verify_password(password: str, stored_hash: str) -> bool:
    try: return argon2.PasswordHasher().verify(stored_hash,password)
    except (VerifyMismatchError,ValueError,TypeError): return False
    except Exception: return False


def get_credential_store() -> Any:
    import keyring
    from leadlift.key_management import is_backend_for_platform
    try: backend=keyring.get_keyring()
    except Exception as exc: raise RuntimeError("Secure key storage is unavailable") from exc
    if not is_backend_for_platform(backend): raise RuntimeError("Secure key storage backend is unavailable")
    return backend


def get_stored_password_hash() -> Optional[str]:
    try: return get_credential_store().get_password(KEY_SERVICE,KEY_NAME)
    except Exception as exc: raise RuntimeError("Secure credential storage could not be read") from exc


def get_stored_username() -> Optional[str]:
    try: return get_credential_store().get_password(KEY_SERVICE,USER_NAME_KEY)
    except Exception as exc: raise RuntimeError("Secure credential storage could not be read") from exc


def store_password_hash(password_hash: str, username: str) -> None:
    if not username or len(username)>128: raise ValueError("Username must be 1–128 characters")
    backend=get_credential_store()
    if backend.get_password(KEY_SERVICE,KEY_NAME) is not None: raise RuntimeError("Credential already exists")
    try:
        backend.set_password(KEY_SERVICE,USER_NAME_KEY,username)
        backend.set_password(KEY_SERVICE,KEY_NAME,password_hash)
        if backend.get_password(KEY_SERVICE,USER_NAME_KEY)!=username or backend.get_password(KEY_SERVICE,KEY_NAME)!=password_hash:
            raise RuntimeError("Credential storage verification failed")
    except Exception as exc:
        try:
            backend.delete_password(KEY_SERVICE,USER_NAME_KEY); backend.delete_password(KEY_SERVICE,KEY_NAME)
        except Exception: pass
        raise RuntimeError("Could not store administrator credentials") from exc


def authenticate(username: str,password: str) -> bool:
    if not username or not password or len(username)>128: return False
    stored_hash=get_stored_password_hash(); stored_user=get_stored_username()
    matches=bool(stored_hash and stored_user and hmac.compare_digest(username,stored_user))
    verifier=stored_hash if matches else _DUMMY_PASSWORD_HASH
    verified=verify_password(password,verifier)
    return bool(matches and verified)


def _validate_password(password: str) -> None:
    if len(password)<14 or len(password)>1024: raise ValueError("Password must contain 14–1024 characters")


def create_initial_user(username: str,password: str) -> None:
    """Provision the sole local administrator by explicit local CLI action."""
    username=(username or "").strip()
    if len(username)<3 or len(username)>128: raise ValueError("Username must contain 3–128 characters")
    _validate_password(password)
    if get_stored_password_hash() is not None: raise RuntimeError("Credential already exists")
    store_password_hash(hash_password(password),username)


def rotate_password(current_password: str,new_password: str) -> None:
    """Rotate verifier in OS keyring; old sessions fail verifier fingerprint checks."""
    _validate_password(new_password)
    username=get_stored_username()
    if not username or not authenticate(username,current_password):
        raise PermissionError("Current administrator credentials are invalid")
    backend=get_credential_store()
    replacement=hash_password(new_password)
    try:
        backend.set_password(KEY_SERVICE,KEY_NAME,replacement)
        if backend.get_password(KEY_SERVICE,KEY_NAME)!=replacement:
            raise RuntimeError("Credential storage verification failed")
    except Exception as exc:
        raise RuntimeError("Administrator password could not be rotated") from exc


def _test_principal() -> Optional[str]:
    """Return only an explicitly injected, context-local test principal."""
    return _TEST_PRINCIPAL_CONTEXT.get()


def _state():
    import streamlit as st
    return st.session_state


def _session_is_valid(touch: bool=True) -> bool:
    # API identity is installed only after the API module verifies a dedicated
    # random bearer token against its OS-keyring digest, and is context-local.
    try:
        from leadlift.api import _API_PRINCIPAL
        if _API_PRINCIPAL.get() is not None:
            return True
    except ImportError:
        pass
    if _test_principal() is not None:
        return True
    try:
        state=_state(); now=time.time()
        issued=float(state.get("leadlift_issued_at",0)); last=float(state.get("leadlift_last_seen",0))
        username=state.get("leadlift_authenticated_user"); fingerprint=state.get("leadlift_credential_fingerprint")
        session_id=state.get("leadlift_session_id")
        if not isinstance(username,str) or not username or not isinstance(session_id,str) or not session_id or not isinstance(fingerprint,str) or not fingerprint or not math.isfinite(issued) or not math.isfinite(last) or issued>now or last>now or last<issued or now-issued>SESSION_ABSOLUTE_SECONDS or now-last>SESSION_IDLE_SECONDS:
            logout(); return False
        with _SESSION_LOCK:
            known=_ACTIVE_SESSIONS.get(session_id)
        if not known or known[0]!=username or known[1]!=fingerprint or known[2]!=issued:
            logout(); return False
        current=get_stored_password_hash()
        if not current or not hmac.compare_digest(fingerprint,hashlib.sha256(current.encode()).hexdigest()):
            logout(); return False
        if touch: state["leadlift_last_seen"]=now
        return True
    except Exception:
        logout()
        return False


def is_authenticated() -> bool:
    """Return only browser-session authentication, never API request identity."""
    try:
        from leadlift.api import _API_PRINCIPAL
        if _API_PRINCIPAL.get() is not None:
            return False
    except ImportError:
        pass
    return _session_is_valid()


def require_auth() -> None:
    if not _session_is_valid(): raise PermissionError("Authentication required or session expired")


def authorize(operation: str,resource: str,record_id: Optional[str]=None) -> str:
    """Authorize the local administrator or enforce API token scopes."""
    require_auth()
    api_principal = None
    api_scopes = frozenset()
    try:
        from leadlift.api import _API_PRINCIPAL, _API_SCOPES
        api_principal = _API_PRINCIPAL.get()
        api_scopes = _API_SCOPES.get()
    except ImportError:
        pass
    if api_principal is not None:
        scope = {"read": "read", "write": "write", "import": "import", "export": "export"}.get(operation)
        try:
            from leadlift.api import _API_OPERATION
            request_operation = _API_OPERATION.get()
        except ImportError:
            request_operation = None
        if operation == "database.access":
            if not api_scopes or request_operation is None:
                raise PermissionError("API operation authorization required")
        else:
            scope_ok = scope in api_scopes or (operation == "import" and "write" in api_scopes)
            if not scope_ok:
                raise PermissionError("API credential scope does not authorize this operation")
            if request_operation == "read" and operation != "read":
                raise PermissionError("Current API operation is read-only")
            if request_operation == "write" and operation not in {"write", "import", "read"}:
                raise PermissionError("Current API operation does not authorize this action")
            if request_operation == "import" and operation not in {"import", "read"}:
                raise PermissionError("Current API operation does not authorize this action")
            if request_operation == "export" and operation not in {"export", "read"}:
                raise PermissionError("Current API operation does not authorize this action")
    resources={"workspace","database","backup","inquiry","customer","followup","template","draft","pipeline","import","export","settings"}
    record_scoped={"inquiry","customer","followup","template","draft"}
    if operation not in {"read","write","import","export","backup","restore","admin","database.access"} or resource not in resources:
        raise PermissionError("Operation is not permitted")
    if resource in record_scoped and not record_id:
        raise PermissionError("Record access is not permitted")
    if record_id is not None and not str(record_id): raise PermissionError("Record access is not permitted")
    return current_user() or ""


def login(username: str,password: str) -> bool:
    if _test_principal() is not None: return True
    principal=(username or "").strip()
    key=hashlib.sha256(principal.casefold().encode("utf-8")).hexdigest()
    now_mono=time.monotonic()
    with _LOGIN_LOCK:
        for old_key in list(_LOGIN_FAILURES):
            recent=[t for t in _LOGIN_FAILURES[old_key] if now_mono-t<_LOGIN_WINDOW_SECONDS]
            if recent: _LOGIN_FAILURES[old_key]=recent
            else: _LOGIN_FAILURES.pop(old_key,None)
        if len(_LOGIN_FAILURES)>4096:
            _LOGIN_FAILURES.pop(next(iter(_LOGIN_FAILURES)))
        _LOGIN_GLOBAL_FAILURES[:]=[t for t in _LOGIN_GLOBAL_FAILURES if now_mono-t<_LOGIN_WINDOW_SECONDS]
        attempts=_LOGIN_FAILURES.get(key,[])
        if len(attempts)>=_LOGIN_MAX_FAILURES or len(_LOGIN_GLOBAL_FAILURES)>=_LOGIN_GLOBAL_MAX_FAILURES: return False
    try: accepted=authenticate(principal,password)
    except Exception: return False
    if not accepted:
        with _LOGIN_LOCK:
            _LOGIN_FAILURES.setdefault(key,[]).append(now_mono)
            _LOGIN_GLOBAL_FAILURES.append(now_mono)
        return False
    with _LOGIN_LOCK: _LOGIN_FAILURES.pop(key,None)
    now=time.time(); stored=get_stored_password_hash(); state=_state()
    session_id=secrets.token_urlsafe(32)
    fingerprint=hashlib.sha256(stored.encode()).hexdigest()
    with _SESSION_LOCK:
        cutoff=now-SESSION_ABSOLUTE_SECONDS
        for stale_id, (_, _, issued_at) in tuple(_ACTIVE_SESSIONS.items()):
            if issued_at < cutoff: _ACTIVE_SESSIONS.pop(stale_id,None)
        _ACTIVE_SESSIONS[session_id]=(principal,fingerprint,now)
    state["leadlift_session_id"]=session_id
    state["leadlift_authenticated_user"]=principal
    state["leadlift_issued_at"]=now; state["leadlift_last_seen"]=now
    state["leadlift_credential_fingerprint"]=fingerprint
    return True


def logout() -> None:
    try: state=_state()
    except Exception: return
    session_id=state.get("leadlift_session_id")
    if isinstance(session_id,str):
        with _SESSION_LOCK: _ACTIVE_SESSIONS.pop(session_id,None)
    for key in tuple(state.keys()):
        if key.startswith("leadlift_"): state.pop(key,None)


def current_user() -> Optional[str]:
    try:
        from leadlift.api import _API_PRINCIPAL
        api_principal = _API_PRINCIPAL.get()
        if api_principal is not None:
            return api_principal
    except ImportError:
        pass
    injected = _test_principal()
    if injected is not None:
        return injected
    if not _session_is_valid(touch=False): return None
    return _state().get("leadlift_authenticated_user")


def verify_user(username: str,password: str) -> bool:
    return authenticate(username,password)


def delete_admin_credentials() -> bool:
    """Delete all administrator authentication credentials from the OS keyring.
    
    Returns True if credentials were found and deleted, False if none existed.
    Does not affect database encryption keys or API tokens.
    """
    backend = get_credential_store()
    deleted_any = False
    
    # Delete password hash
    if backend.get_password(KEY_SERVICE, KEY_NAME) is not None:
        backend.delete_password(KEY_SERVICE, KEY_NAME)
        deleted_any = True
    
    # Delete username
    if backend.get_password(KEY_SERVICE, USER_NAME_KEY) is not None:
        backend.delete_password(KEY_SERVICE, USER_NAME_KEY)
        deleted_any = True
    
    # Invalidate any active sessions for the deleted credentials
    with _SESSION_LOCK:
        _ACTIVE_SESSIONS.clear()
    
    return deleted_any
