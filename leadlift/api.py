"""Authenticated, loopback-only JSON API for local LEADLIFT integrations.

Request credentials and identities are context-local to the server request and
are deliberately distinct from Streamlit's browser-session state. Only vetted
application services/repositories are called; callers never receive SQL access.
"""
from __future__ import annotations

import csv
import hashlib
import hmac
import io
import ipaddress
import json
import logging
import secrets
import sys
import threading
import time
from contextlib import contextmanager
from contextvars import ContextVar
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Iterator
from urllib.parse import parse_qs, unquote, urlsplit

from leadlift import auth

API_TOKEN_SERVICE = "LEADLIFT_API"
API_TOKEN_KEY = "active_token_record"
_API_PRINCIPAL: ContextVar[str | None] = ContextVar("leadlift_api_principal", default=None)
_API_SCOPES: ContextVar[frozenset[str]] = ContextVar("leadlift_api_scopes", default=frozenset())
_API_OPERATION: ContextVar[str | None] = ContextVar("leadlift_api_operation", default=None)
_LOG = logging.getLogger("leadlift.api")
_TOKEN_LIFETIME = 90 * 24 * 60 * 60
_BODY_LIMIT = 5 * 1024 * 1024
_RATE_LIMIT = 60
_RATE_WINDOW = 60
_RATE_LOCK = threading.Lock()
_RATE_BUCKETS: dict[str, list[float]] = {}


def provision_token(scopes: tuple[str, ...] = ("read",), *, rotate: bool = False) -> str:
    """Create the sole active credential, or atomically replace it when requested."""
    scopes = tuple(sorted(set(scopes)))
    if not scopes or not set(scopes) <= {"read", "write", "import", "export"}:
        raise ValueError("Unsupported API token scope")
    store = auth.get_credential_store()
    if not store.get_password(auth.KEY_SERVICE, auth.KEY_NAME) or not store.get_password(auth.KEY_SERVICE, auth.USER_NAME_KEY):
        raise RuntimeError("Provision the local administrator before creating API credentials")
    previous = store.get_password(API_TOKEN_SERVICE, API_TOKEN_KEY)
    if previous and not rotate:
        raise RuntimeError("An API token already exists; use rotate-api-token to replace it")
    token = "ll_" + secrets.token_urlsafe(40)
    now = int(time.time())
    record = {"digest": hashlib.sha256(token.encode()).hexdigest(), "scopes": scopes,
              "issued_at": now, "expires_at": now + _TOKEN_LIFETIME}
    encoded = json.dumps(record, separators=(",", ":"))
    try:
        store.set_password(API_TOKEN_SERVICE, API_TOKEN_KEY, encoded)
        stored = store.get_password(API_TOKEN_SERVICE, API_TOKEN_KEY) or ""
        if not hmac.compare_digest(stored, encoded):
            raise RuntimeError("API credential storage verification failed")
    except Exception as exc:
        try:
            if previous:
                store.set_password(API_TOKEN_SERVICE, API_TOKEN_KEY, previous)
            else:
                store.delete_password(API_TOKEN_SERVICE, API_TOKEN_KEY)
        except Exception:
            _LOG.error("API credential rollback failed")
        raise RuntimeError("Could not securely provision API credential") from exc
    _LOG.info("API credential provisioned; scopes=%s", ",".join(scopes))
    return token


def rotate_token(scopes: tuple[str, ...] | None = None) -> str:
    """Replace the active token, preserving its scopes unless explicitly changed."""
    if scopes is None:
        raw = auth.get_credential_store().get_password(API_TOKEN_SERVICE, API_TOKEN_KEY)
        try:
            current = json.loads(raw) if raw else None
            scopes = tuple(current["scopes"])
            if not scopes:
                raise ValueError
        except (ValueError, TypeError, KeyError):
            raise RuntimeError("No valid active API token exists to rotate") from None
    return provision_token(scopes, rotate=True)


def provision_read_token() -> str:
    """Compatibility wrapper for a read-only token."""
    return provision_token(("read",))


def revoke_token() -> bool:
    """Revoke the active token in the OS credential store and verify removal."""
    store = auth.get_credential_store()
    if not store.get_password(API_TOKEN_SERVICE, API_TOKEN_KEY):
        return False
    store.delete_password(API_TOKEN_SERVICE, API_TOKEN_KEY)
    if store.get_password(API_TOKEN_SERVICE, API_TOKEN_KEY) is not None:
        raise RuntimeError("API credential revocation could not be verified")
    _LOG.info("API credential revoked")
    return True


def _verified_record(token: str) -> dict | None:
    if not isinstance(token, str) or len(token) < 24 or len(token) > 256:
        return None
    try:
        raw = auth.get_credential_store().get_password(API_TOKEN_SERVICE, API_TOKEN_KEY)
        record = json.loads(raw) if raw else None
        digest = hashlib.sha256(token.encode("utf-8")).hexdigest()
        now = int(time.time())
        if (not isinstance(record, dict) or not isinstance(record.get("digest"), str)
                or not hmac.compare_digest(digest, record["digest"])
                or not isinstance(record.get("expires_at"), int) or record["expires_at"] <= now
                or not isinstance(record.get("issued_at"), int) or record["issued_at"] > now
                or not isinstance(record.get("scopes"), list)
                or not set(record["scopes"]) <= {"read", "write", "import", "export"}):
            return None
        return record
    except Exception:
        return None


@contextmanager
def _authenticated_request(token: str) -> Iterator[bool]:
    record = _verified_record(token)
    username = None
    if record:
        try:
            username = auth.get_stored_username()
        except Exception:
            record = None
    # Always install empty values first, so failed verification cannot retain
    # any context inherited by unusual test/embedding executors.
    _API_PRINCIPAL.set(username if record and username else None)
    _API_SCOPES.set(frozenset(record["scopes"]) if record and username else frozenset())
    _API_OPERATION.set(None)
    try:
        yield bool(record and username)
    finally:
        # Deliberately clear rather than restore a context value: request
        # identity must never leak across sequential or nested executions.
        _API_OPERATION.set(None)
        _API_SCOPES.set(frozenset())
        _API_PRINCIPAL.set(None)


def authorize_request(operation: str, resource: str, record_id: str | None = None) -> str:
    """Enforce token scope and existing application authorization per operation."""
    principal = _API_PRINCIPAL.get()
    scopes = _API_SCOPES.get()
    required = "read" if operation == "read" else "write"
    if operation == "import":
        required = "import"
    elif operation == "export":
        required = "export"
    if principal is None or required not in scopes:
        raise PermissionError("API authorization required")
    user = auth.authorize(operation, resource, record_id)
    _API_OPERATION.set(operation)
    return user


def _json_bytes(value: object) -> bytes:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), default=str).encode("utf-8")


def _validate_inquiry_payload(body: dict) -> None:
    """Bound user-controlled strings before Pydantic/service persistence."""
    import re
    limits = {"customer_name": 200, "customer_email": 254, "customer_phone": 80,
              "organization": 200, "requested_service": 500, "budget_stated": 200,
              "timeline_stated": 200, "original_text": 50000}
    for field, maximum in limits.items():
        if field not in body or body[field] is None:
            continue
        value = body[field]
        if not isinstance(value, str) or len(value) > maximum:
            raise ValueError("Field is invalid or exceeds its allowed length")
        if field == "customer_email" and value and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
            raise ValueError("Email is invalid")


def _safe_inquiry(item) -> dict:
    """Return only documented business fields; omit internal processing data."""
    data = item.model_dump(mode="json")
    allowed = {"inquiry_id", "source", "customer_name", "customer_email", "customer_phone",
               "organization", "requested_service", "budget_stated", "timeline_stated",
               "classification", "priority_score", "priority_explanation", "status",
               "original_text", "received_at", "created_at", "updated_at"}
    result = {key: data[key] for key in allowed if key in data}
    if isinstance(result.get("original_text"), str):
        result["original_text"] = result["original_text"][:10000]
    return result


class _Handler(BaseHTTPRequestHandler):
    server_version = "LEADLIFT-API"
    sys_version = ""

    def setup(self) -> None:
        super().setup()
        self.connection.settimeout(10)

    def log_message(self, fmt: str, *args: object) -> None:
        return

    def send_error(self, code: int, message: str | None = None, explain: str | None = None) -> None:
        code_name = {400: "invalid_request", 414: "uri_too_long", 501: "method_not_allowed"}.get(code, "request_error")
        self._error(code, code_name, "The HTTP request could not be processed")

    def _send(self, status: int, payload: object, extra_headers: dict[str, str] | None = None) -> None:
        body = _json_bytes(payload)
        if len(body) > _BODY_LIMIT:
            status = 413
            body = b'{"error":{"code":"response_too_large","message":"Response exceeds the allowed size"}}'
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        for key, value in (extra_headers or {}).items():
            self.send_header(key, value)
        self.end_headers()
        self.wfile.write(body)

    def _error(self, status: int, code: str, message: str) -> None:
        self._send(status, {"error": {"code": code, "message": message}})

    def _rate_limited(self, token_digest: str) -> bool:
        now = time.monotonic()
        with _RATE_LOCK:
            events = [stamp for stamp in _RATE_BUCKETS.get(token_digest, []) if now - stamp < _RATE_WINDOW]
            if len(events) >= _RATE_LIMIT:
                _RATE_BUCKETS[token_digest] = events
                return True
            events.append(now)
            _RATE_BUCKETS[token_digest] = events
            if len(_RATE_BUCKETS) > 4096:
                _RATE_BUCKETS.pop(next(iter(_RATE_BUCKETS)))
            return False

    def _body(self) -> dict:
        raw_length = self.headers.get("Content-Length", "0")
        if not raw_length.isdigit():
            raise ValueError("invalid body length")
        length = int(raw_length)
        if length > _BODY_LIMIT:
            raise OverflowError
        if self.headers.get_content_type() != "application/json":
            raise TypeError("content type")
        value = json.loads(self.rfile.read(length) or b"{}")
        if not isinstance(value, dict):
            raise TypeError("body object")
        return value

    def _request(self, method: str) -> None:
        if len(self.path) > 8192:
            self._error(414, "uri_too_long", "Request target exceeds the allowed size")
            return
        host = (self.headers.get("Host", "") or "").lower()
        hostname = urlsplit("//" + host).hostname or ""
        if hostname not in {"127.0.0.1", "localhost", "::1"}:
            self._error(400, "invalid_host", "Host header is not allowed")
            return
        peer = str(self.client_address[0]) if self.client_address else "unknown"
        if self._rate_limited("peer:" + peer):
            self._error(429, "rate_limited", "Request limit exceeded")
            return
        target = urlsplit(self.path)
        path = target.path
        if path == "/api/v1/health" and method == "GET":
            if target.query:
                self._error(400, "invalid_request", "Health endpoint does not accept query parameters")
                return
            self._send(200, {"status": "ok"})
            return
        header = self.headers.get("Authorization", "")
        scheme, sep, credential = header.partition(" ")
        token = credential.strip() if sep and scheme.lower() == "bearer" else ""
        record = _verified_record(token)
        if not record:
            _LOG.warning("API request rejected: authentication failed")
            self._error(401, "unauthorized", "Valid API bearer token required")
            return
        token_digest = record["digest"]
        if self._rate_limited("token:" + token_digest):
            self._error(429, "rate_limited", "Request limit exceeded")
            return
        with _authenticated_request(token) as authenticated:
            if not authenticated:
                self._error(401, "unauthorized", "Valid API bearer token required")
                return
            try:
                self._dispatch(method, path, parse_qs(target.query, strict_parsing=True) if target.query else {})
            except PermissionError:
                self._error(403, "forbidden", "This credential is not authorized for the requested operation")
            except (ValueError, TypeError, json.JSONDecodeError):
                self._error(400, "invalid_request", "Request parameters or body are invalid")
            except OverflowError:
                self._error(413, "payload_too_large", "Request body exceeds 5 MiB")
            except LookupError:
                self._error(404, "not_found", "Requested record was not found")
            except Exception as exc:
                _LOG.error("API operation failed exception_type=%s", type(exc).__name__)
                self._error(500, "internal_error", "Request could not be completed")

    def _dispatch(self, method: str, path: str, query: dict[str, list[str]]) -> None:
        if method != "GET" and query:
            raise ValueError("Query parameters are not accepted on this operation")
        from leadlift.models import FollowUpTask, Inquiry, InquiryStatus
        from leadlift.repository import get_repository
        from leadlift import analytics
        from leadlift.search import unified_search
        from leadlift.workflows import transition_inquiry
        repository = get_repository()
        if path == "/api/v1/inquiries":
            if method == "GET":
                allowed = {"limit", "offset", "status", "q"}
                if set(query) - allowed: raise ValueError
                limit = _one_int(query, "limit", 50, 1, 100)
                offset = _one_int(query, "offset", 0, 0, 10000)
                status = _one(query, "status")
                selected = InquiryStatus(status) if status else None
                authorize_request("read", "workspace")
                if _one(query, "q"):
                    result = unified_search(_one(query, "q"), entity_types=("inquiry",), status=_status_filter(status),
                                            limit=limit, offset=offset)
                    self._send(200, {"data": result["items"], "pagination": {"limit": limit, "offset": offset, "total": result["total"]}})
                else:
                    records = repository.get_all(status=selected, limit=limit + offset)
                    page = records[offset:offset + limit]
                    self._send(200, {"data": [_safe_inquiry(x) for x in page], "pagination": {"limit": limit, "offset": offset, "returned": len(page)}})
                return
            if method == "POST":
                authorize_request("write", "inquiry", "new")
                body = self._body()
                allowed = {"source", "customer_name", "customer_email", "customer_phone", "organization", "requested_service", "budget_stated", "timeline_stated", "original_text"}
                if set(body) - allowed or not isinstance(body.get("original_text"), str): raise ValueError
                _validate_inquiry_payload(body)
                inquiry = Inquiry.model_validate(body)
                existing, inserted = repository.save_if_not_duplicate(inquiry)
                status = 201 if inserted else 200
                self._send(status, {"data": _safe_inquiry(existing), "created": inserted})
                _audit("inquiry_created" if inserted else "inquiry_duplicate", existing.inquiry_id)
                return
        if path.startswith("/api/v1/inquiries/"):
            parts = [unquote(part) for part in path.split("/") if part]
            if len(parts) == 4:
                inquiry_id = parts[3]
                if parts[3] == "search" and method == "GET":
                    if set(query) - {"q", "status", "limit", "offset"}: raise ValueError
                    authorize_request("read", "workspace")
                    q = _one(query, "q")
                    if not q: raise ValueError
                    result = unified_search(q, entity_types=("inquiry",), status=_status_filter(_one(query, "status")),
                                            limit=_one_int(query, "limit", 50, 1, 100), offset=_one_int(query, "offset", 0, 0, 10000))
                    self._send(200, result); return
                if parts[3] == "export" and method == "GET":
                    if query: raise ValueError
                    authorize_request("export", "export")
                    records = repository.get_all(limit=10000)
                    _audit("inquiry_export", str(len(records)))
                    self._send(200, {"data": [_safe_inquiry(x) for x in records]}); return
                if method == "GET":
                    if query: raise ValueError
                    authorize_request("read", "inquiry", inquiry_id)
                    inquiry = repository.get(inquiry_id)
                    if inquiry is None: raise LookupError
                    history = repository.get_status_history(inquiry_id)
                    self._send(200, {"data": _safe_inquiry(inquiry), "activity": [x.model_dump(mode="json") for x in history]}); return
                if method == "PATCH":
                    authorize_request("write", "inquiry", inquiry_id)
                    inquiry = repository.get(inquiry_id)
                    if inquiry is None: raise LookupError
                    body = self._body()
                    mutable = {"customer_name", "customer_email", "customer_phone", "organization", "requested_service", "budget_stated", "timeline_stated", "original_text"}
                    if not body or set(body) - mutable: raise ValueError
                    _validate_inquiry_payload(body)
                    inquiry = Inquiry.model_validate({**inquiry.model_dump(mode="python"), **body})
                    repository.update(inquiry)
                    _audit("inquiry_updated", inquiry_id)
                    self._send(200, {"data": _safe_inquiry(inquiry)}); return
            if len(parts) == 5 and parts[4] == "status" and method == "POST":
                inquiry_id = parts[3]
                authorize_request("write", "inquiry", inquiry_id)
                body = self._body()
                reason = body.get("reason", "")
                if (set(body) - {"status", "reason"} or not isinstance(body.get("status"), str)
                        or not isinstance(reason, str) or len(reason) > 500): raise ValueError
                transition_inquiry(inquiry_id, body["status"], reason)
                item = repository.get(inquiry_id)
                if item is None: raise LookupError
                self._send(200, {"data": _safe_inquiry(item)}); return
        if path == "/api/v1/followups":
            if method == "GET":
                if set(query) - {"completed", "limit"}: raise ValueError
                completed = _one(query, "completed")
                if completed not in {None, "true", "false"}: raise ValueError
                authorize_request("read", "workspace")
                items = repository.get_all_tasks(include_completed=completed == "true", limit=_one_int(query, "limit", 100, 1, 500))
                self._send(200, {"data": [x.model_dump(mode="json") for x in items]}); return
            if method == "POST":
                authorize_request("write", "followup", "new")
                body = self._body()
                allowed = {"inquiry_id", "description", "due_at", "assigned_to", "notes"}
                if set(body) - allowed: raise ValueError
                for field, maximum in {"description": 2000, "assigned_to": 128, "notes": 10000}.items():
                    value = body.get(field)
                    if value is not None and (not isinstance(value, str) or len(value) > maximum): raise ValueError
                item = FollowUpTask.model_validate(body)
                if repository.get(item.inquiry_id) is None: raise LookupError
                repository.save_task(item)
                _audit("followup_created", item.task_id)
                self._send(201, {"data": item.model_dump(mode="json")}); return
        if path.startswith("/api/v1/followups/") and method == "POST" and path.endswith("/complete"):
            task_id = unquote(path.split("/")[-2])
            task = repository.get_task(task_id)
            if task is None: raise LookupError
            authorize_request("write", "followup", task_id)
            repository.complete_task(task_id)
            _audit("followup_completed", task_id)
            self._send(200, {"data": {"task_id": task_id, "completed": True}}); return
        if path == "/api/v1/customers" and method == "POST":
            authorize_request("write", "customer", "new")
            body = self._body()
            allowed = {"display_name", "email", "phone", "organization"}
            if set(body) - allowed or any(not isinstance(value, str) for value in body.values()): raise ValueError
            from leadlift.workspace import create_customer
            customer_id = create_customer(body.get("display_name", ""), body.get("email", ""), body.get("phone", ""), body.get("organization", ""))
            _audit("customer_created", customer_id)
            self._send(201, {"data": {"customer_id": customer_id}}); return
        if path.startswith("/api/v1/customers/"):
            parts = [unquote(part) for part in path.split("/") if part]
            if len(parts) == 4:
                if method == "GET" and query: raise ValueError
                customer_id = parts[3]
                authorize_request("read" if method == "GET" else "write", "customer", customer_id)
                from leadlift.workspace import customer_profile, update_customer
                profile = customer_profile(customer_id)
                if profile is None: raise LookupError
                if method == "GET":
                    customer = profile["customer"]
                    fields = ("customer_id", "display_name", "email", "phone", "organization", "created_at", "updated_at")
                    self._send(200, {"data": {key: customer.get(key) for key in fields},
                                     "notes": profile["notes"], "inquiries": [_safe_inquiry(Inquiry.model_validate(row)) for row in profile["inquiries"]]})
                    return
                if method == "PATCH":
                    body = self._body()
                    allowed = {"display_name", "email", "phone", "organization"}
                    if not body or set(body) - allowed or any(not isinstance(value, str) for value in body.values()): raise ValueError
                    update_customer(customer_id, **body)
                    updated = customer_profile(customer_id)["customer"]
                    fields = ("customer_id", "display_name", "email", "phone", "organization", "created_at", "updated_at")
                    _audit("customer_updated", customer_id)
                    self._send(200, {"data": {key: updated.get(key) for key in fields}}); return
            if len(parts) == 5 and parts[4] == "notes":
                customer_id = parts[3]
                if method == "GET":
                    if query: raise ValueError
                    authorize_request("read", "customer", customer_id)
                    from leadlift.workspace import customer_profile
                    profile = customer_profile(customer_id)
                    if profile is None: raise LookupError
                    self._send(200, {"data": profile["notes"]}); return
                if method == "POST":
                    authorize_request("write", "customer", customer_id)
                    body = self._body()
                    if set(body) != {"note"} or not isinstance(body["note"], str): raise ValueError
                    from leadlift.workspace import customer_profile, add_customer_note
                    if customer_profile(customer_id) is None: raise LookupError
                    note_id = add_customer_note(customer_id, body["note"])
                    _audit("customer_note_added", customer_id)
                    self._send(201, {"data": {"note_id": note_id}}); return
        if path == "/api/v1/search" and method == "GET":
            if set(query) - {"q", "type", "status", "limit", "offset"}: raise ValueError
            authorize_request("read", "workspace")
            q = _one(query, "q")
            if not q: raise ValueError
            types = tuple(query.get("type", ["inquiry", "customer", "note", "followup", "draft"]))
            result = unified_search(q, entity_types=types, status=_status_filter(_one(query, "status")),
                                    limit=_one_int(query, "limit", 50, 1, 100), offset=_one_int(query, "offset", 0, 0, 10000))
            self._send(200, result); return
        if path == "/api/v1/reports/summary" and method == "GET":
            if set(query) - {"days"}: raise ValueError
            authorize_request("read", "workspace")
            self._send(200, {"data": analytics.performance_metrics(_one_int(query, "days", 30, 1, 3650))}); return
        if path in {"/api/v1/import/inquiries", "/api/v1/import/customers"} and method == "POST":
            authorize_request("import", "import")
            body = self._body()
            if set(body) != {"csv"} or not isinstance(body["csv"], str) or len(body["csv"].encode("utf-8")) > 5 * 1024 * 1024: raise ValueError
            if sum(1 for _ in csv.reader(io.StringIO(body["csv"]))) > 5001: raise ValueError
            if path.endswith("/customers"):
                from leadlift.workspace import import_customers_csv
                result = import_customers_csv(body["csv"], commit=True)
                accepted = result["accepted"]
                rejected = len(result["errors"])
                duplicates = result["duplicates"]
            else:
                from leadlift.adapters.csv import CSVAdapter
                result = CSVAdapter().process(body["csv"], preview=False)
                accepted, rejected, duplicates = result.accepted, result.rejected, result.duplicates
            _audit("inquiry_import" if path.endswith("/inquiries") else "customer_import", str(accepted))
            self._send(200, {"accepted": accepted, "rejected": rejected, "duplicates": duplicates}); return
        if method not in {"GET", "POST", "PATCH"}:
            self._error(405, "method_not_allowed", "HTTP method is not supported for this endpoint")
        else:
            self._error(404, "not_found", "Endpoint not found")

    def do_GET(self): self._request("GET")
    def do_POST(self): self._request("POST")
    def do_PATCH(self): self._request("PATCH")
    def do_PUT(self): self._request("PUT")
    def do_DELETE(self): self._request("DELETE")
    def do_OPTIONS(self): self._error(405, "method_not_allowed", "HTTP method is not supported for this endpoint")


def _one(query: dict[str, list[str]], key: str) -> str | None:
    values = query.get(key, [])
    if len(values) > 1: raise ValueError
    return values[0] if values else None


def _one_int(query: dict[str, list[str]], key: str, default: int, minimum: int, maximum: int) -> int:
    raw = _one(query, key)
    value = default if raw is None else int(raw)
    if not minimum <= value <= maximum: raise ValueError
    return value


def _status_filter(value: str | None) -> str | None:
    if value is None:
        return None
    from leadlift.models import InquiryStatus
    return InquiryStatus(value).value


def _audit(action: str, record_id: str) -> None:
    # Persist only action/entity identifiers, never bearer tokens or record data.
    import uuid
    from leadlift.db import get_db
    details = json.dumps({"principal": (_API_PRINCIPAL.get() or "")[:128], "channel": "api"})
    marker = _API_OPERATION.set("audit")
    try:
        with get_db() as conn:
            conn.execute("INSERT INTO audit_events(event_id,action,entity_type,entity_id,details_json) VALUES(?,?,?,?,?)",
                         (str(uuid.uuid4()), action[:80], "api", record_id[:80], details))
            conn.commit()
    except Exception as exc:
        # Never turn a committed business operation into a misleading 500.
        _LOG.error("API audit persistence failed exception_type=%s action=%s", type(exc).__name__, action[:80])
    finally:
        _API_OPERATION.reset(marker)
    _LOG.info("API action=%s record_id=%s", action[:80], record_id[:80])


class _BoundedThreadingHTTPServer(ThreadingHTTPServer):
    """Bound worker concurrency so local clients cannot exhaust server threads."""
    daemon_threads = True
    block_on_close = True

    def __init__(self, *args, **kwargs):
        self._worker_slots = threading.BoundedSemaphore(16)
        super().__init__(*args, **kwargs)

    def process_request(self, request, client_address):
        if not self._worker_slots.acquire(blocking=False):
            self.shutdown_request(request)
            return
        try:
            super().process_request(request, client_address)
        except Exception:
            self._worker_slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._worker_slots.release()

    def handle_error(self, request, client_address):
        exc = sys.exc_info()[1]
        _LOG.error("API connection handler failed exception_type=%s", type(exc).__name__ if exc else "unknown")


def serve(host: str = "127.0.0.1", port: int = 8765) -> None:
    """Serve on loopback only. Remote/TLS mode requires a separately reviewed deployment."""
    try:
        if not ipaddress.ip_address(host).is_loopback:
            raise ValueError
    except ValueError as exc:
        raise ValueError("The LEADLIFT API may bind only to loopback") from exc
    if not 1 <= int(port) <= 65535: raise ValueError("Port must be between 1 and 65535")
    server = _BoundedThreadingHTTPServer((host, int(port)), _Handler)
    try:
        server.serve_forever()
    finally:
        server.server_close()
