# LEADLIFT API v1

## Intended use and network boundary

Architecture records describe LEADLIFT as a local, single-administrator browser workspace; they do not authorize hosted or public API exposure. This API is therefore for integrations running on the same trusted computer. It binds to `127.0.0.1` only and validates loopback Host headers. The API has no remote bind option, TLS termination, trusted-proxy mode, CORS enablement, or public deployment configuration. A future hosted API requires a separate reviewed deployment design (TLS, trusted ingress/host policy, shared rate limiting, identity/scopes, audit and key lifecycle); changing a bind address is not supported as a remote-access mechanism.

The API never exposes SQL, database paths, backups or admin operations. Data access uses existing inquiry/customer/workflow services and SQLCipher-backed repository boundaries. Browser sessions and API tokens are separate identities. One local administrator still owns the entire local dataset; there is no tenant boundary or record-level multi-user ACL.

## Credentials and lifecycle

Run `python run.py create-api-token` to provision a read-only token, or `python run.py create-api-write-token` to provision a token with read, write, import and export scopes. `python run.py rotate-api-token` replaces the one active credential (immediately invalidating its predecessor while preserving its scopes); `python run.py revoke-api-token` deletes it. Provisioning is local-owner CLI functionality. Tokens are random, displayed once, and only their SHA-256 verifier, scope list, issue time and expiry are stored in the OS credential store. The token expires after 90 days. Do not pass tokens in URLs, logs, source control, shell history or browser code; send `Authorization: Bearer ...` over loopback only. Responses use `Cache-Control: no-store` and do not echo credentials.

The implementation supports one active token at a time. Rotating for a second integration invalidates the first token; multi-token issuance/revocation and per-client identity are not implemented. Rate limiting is process-local (60 requests/minute per peer and credential), handler concurrency is capped at 16 workers, and client socket reads time out after 10 seconds. These limits reset on restart; they are appropriate only for this loopback single-process use. Write/import operations emit data-minimized application audit events and safe operational logs. Never tunnel the loopback listener to remote clients.

## Authentication, authorization and responses

All endpoints except `/api/v1/health` require a valid bearer token, and every data operation checks its token scope plus the existing application authorization boundary. The read token cannot create, edit, transition, import or export. Write token currently carries the explicit scopes `read`, `write`, `import`, `export`. Pipeline administration, deletion and other admin-only operations are not exposed. The API principal and scopes are installed in request-local context and cleared in `finally`; they are not Streamlit session state. A database scope also requires an authorized API operation context. Read/export API connections enable SQLCipher/SQLite `query_only`, so a read route cannot turn its database connection into a write shortcut. Shared mutation services check API scopes again where applicable.

Error envelope: `{ "error": { "code": "...", "message": "..." } }`. Status codes: 200 success, 201 created, 400 invalid input, 401 invalid/missing/expired/revoked credential, 403 insufficient scope, 404 missing endpoint/record, 413 body over 5 MiB, 414 request target too long, 429 rate limited, 500 generic failure. Server error responses do not include exception text, tokens, payloads or private record data. JSON request and response bodies are limited to 5 MiB; query targets are limited to 8 KiB. Inquiry `original_text` returned in API results is capped at 10,000 characters per record. All API request handlers authenticate independently.

## Endpoints

| Method and path | Scope | Request | Response |
|---|---|---|---|
| `GET /api/v1/health` | none; liveness only | none | `{ "status": "ok" }` |
| `GET /api/v1/inquiries?limit=50&offset=0&status=New&q=term` | read | Query: limit 1–100, offset 0–10000, optional exact status and bounded search term | `{ data: [...], pagination: {...} }` with allow-listed business fields |
| `GET /api/v1/inquiries/{id}` | read | none | `{ data: {...}, activity: [...] }` |
| `GET /api/v1/inquiries/search?q=term&status=New&limit=50&offset=0` | read | Required q; optional exact status, limit 1–100 and offset 0–10000 | Unified inquiry search results |
| `POST /api/v1/inquiries` | write | JSON: `original_text` (required), optional `source`, `customer_name`, `customer_email`, `customer_phone`, `organization`, `requested_service`, `budget_stated`, `timeline_stated` | 201 created or 200 duplicate; `{ data, created }` |
| `PATCH /api/v1/inquiries/{id}` | write | JSON with one or more mutable customer/request fields; unknown and immutable fields rejected | `{ data: ... }` |
| `POST /api/v1/inquiries/{id}/status` | write | `{ "status": "Contacted", "reason": "..." }` | Updated inquiry, subject to configured stage transitions and status prerequisites |
| `GET /api/v1/inquiries/export` | export | none | JSON data containing allow-listed inquiry fields |
| `GET /api/v1/followups?completed=false&limit=100` | read | Query: completion flag and limit 1–500 | `{ data: [...] }` |
| `POST /api/v1/followups` | write | JSON `inquiry_id`, `description`, ISO-8601 `due_at`, optional `assigned_to`, `notes` | 201 `{ data: ... }` |
| `POST /api/v1/followups/{id}/complete` | write | no body | `{ data: { task_id, completed } }` |
| `POST /api/v1/customers` | write | JSON `display_name`, optional `email`, `phone`, `organization` | 201 `{ data: { customer_id } }` |
| `GET /api/v1/customers/{id}` | read | none | Bounded customer profile, notes and associated inquiry summaries |
| `PATCH /api/v1/customers/{id}` | write | One or more validated customer fields | Updated allow-listed customer data |
| `GET /api/v1/customers/{id}/notes` | read | none | `{ data: [...] }` |
| `POST /api/v1/customers/{id}/notes` | write | `{ "note": "..." }` | 201 `{ data: { note_id } }` |
| `GET /api/v1/search?q=...&type=inquiry&type=customer` | read | Required query; optional repeated entity type, status, pagination | Search service result with bounded snippets |
| `GET /api/v1/reports/summary?days=30` | read | days 1–3650 | Recorded performance metrics |
| `POST /api/v1/import/inquiries` | import | `{ "csv": "..." }` (CSV adapter validations apply) | Accepted/rejected/duplicate counts |
| `POST /api/v1/import/customers` | import | `{ "csv": "..." }` (customer CSV validation, limits, duplicate review) | Accepted/rejected/duplicate counts |

No route creates/removes administrators, edits system settings, configures global pipeline policy, restores backups, deletes leads/customers, or invokes arbitrary database queries. Imports are committed operations, not previews; callers should validate files locally before submission. Export includes customer data and should be treated as sensitive.

## Examples

```sh
python run.py create-api-token
python run.py api

curl --fail-with-body \
  -H "Authorization: Bearer $LEADLIFT_API_TOKEN" \
  'http://127.0.0.1:8765/api/v1/inquiries?limit=20&offset=0'

curl --fail-with-body -X POST \
  -H "Authorization: Bearer $LEADLIFT_API_TOKEN" \
  -H 'Content-Type: application/json' \
  --data '{"original_text":"Please contact me about a roof inspection","customer_name":"Amina"}' \
  http://127.0.0.1:8765/api/v1/inquiries
```

The token belongs in a protected local secret manager or process environment, not a URL or browser application. Treat exports and API responses as sensitive customer data.
