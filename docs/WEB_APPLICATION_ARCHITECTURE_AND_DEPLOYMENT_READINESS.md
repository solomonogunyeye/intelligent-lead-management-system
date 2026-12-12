# LEADLIFT web application architecture and deployment readiness

**Assessment date:** 2026-12-09
**Status:** Architecture assessment only. No hosting migration, infrastructure provisioning, public deployment, or change to the localhost owner-testing configuration is included.
**Source reviewed:** accessible local working-tree overlay at HEAD `eb72e5d50beb6714455b8351e8490af8af953b1b`. A read-only `git ls-remote` observed published ref `6fda149719e4f61c3c5608822d98e2db65ae5821`, but its commit object is absent locally and its source was not reviewed in this remediation. The Windows checkout was not accessible. Findings below distinguish observed local code from recommendations and user-reported platform facts.

## Executive summary

LEADLIFT is already a **browser-based web application**: a Python Streamlit server renders and serves the UI to a browser, and the Python process owns authentication, application workflows, and SQLCipher data access. Running that server on the owner's Windows computer at `127.0.0.1` is a local-hosted testing/development configuration; it does not make the product a native Windows desktop application. No Electron, Tauri, native window shell, or Windows-only frontend is present.

The current product/security model is a **single local administrator and one local workspace**. Streamlit can serve multiple browser connections technically, but LEADLIFT does not implement separate user identities, tenant isolation, staff roles, or per-user record permissions. Authentication is based on one Argon2id verifier in a host OS keyring and Streamlit server-side session state. These assumptions are unsuitable as-is for an internet-facing multi-user website.

The recommended direction is to retain the browser-based product and local Windows owner-testing flow, then separately design a production web service. Start with a single application instance behind a managed TLS reverse proxy and durable local block storage, plus a production-grade key-management adapter; keep the service private until multi-user authorization, secret management, backups/recovery, deployment operations, and threat-model gates are implemented and tested. Decide whether to retain SQLCipher for a single-instance pilot or move to a client/server database before scaling concurrent hosted users. No public launch is authorized by this assessment.

## 1. Verified current architecture

### Request and runtime shape

- `leadlift/ui.py` is a Streamlit application entry point containing navigation and UI views. It emits a page that the browser renders; it is not a desktop GUI toolkit.
- `run.py` performs startup preflight, initializes/migrates the database for normal launch, and starts `python -m streamlit run leadlift/ui.py`. It explicitly passes Streamlit CORS and XSRF protection flags and binds to `127.0.0.1` by default. Binding to `0.0.0.0` requires explicit `LEADLIFT_SERVER_ADDRESS` configuration and emits a warning.
- A normal launch is browser/server: browser HTTP/WebSocket traffic reaches the Python Streamlit process; UI callbacks and business operations execute in the Python process. A separately launched, optional local JSON API is now available at `127.0.0.1:8765`; it shares the local repository and is not a public or remote API service. There is still no separately deployed REST API/frontend pair.
- `scripts/run_windows.ps1` invokes the project-local Windows Python environment and `run.py`. It does not package a desktop app or launch an embedded browser. `scripts/setup_windows.ps1` prepares a source checkout for local owner testing.
- Windows-specific dependency preparation is `pywin32-ctypes` for keyring's Credential Manager backend, documented in `pyproject.toml`/`requirements-lock.txt`. It supports Windows host testing; it does not define the web frontend or require a Windows production server. Production hosting may run Linux, subject to a separately verified supported runtime, SQLCipher build, and key-management backend.

### Persistence and security as implemented

- `leadlift/db.py` uses SQLCipher through `sqlcipher3`, schema migrations, a process-local re-entrant lifecycle lock, authenticated DB access scopes, and encrypted backups. Existing SQLite/SQLCipher persistence is file-based, not a network database service.
- `leadlift/key_management.py` accepts specific native backend classes for Windows, macOS and Linux. Database and backup keys are separate entries. `leadlift/preflight.py` validates a disposable encrypted SQLCipher round trip and temporary OS-keyring access; it rejects unavailable or inappropriate backends.
- `leadlift/auth.py` supports a single administrator, storing the username and Argon2id verifier in the OS keyring. Authentication/authorization is server-side, with Streamlit session state, idle and absolute expiry, credential fingerprint invalidation, and in-process failed-login throttling. There is no user table, tenant model, invitation/recovery flow, staff role model, or per-record ownership policy.
- `leadlift/ui.py` protects the workspace with authentication and calls backend authorization scopes. The current authorization grants the one local administrator workspace-wide access; it is not multi-user authorization.
- The app has an explicit loopback default and Streamlit CORS/XSRF flags in the custom launcher. The Streamlit server is not configured here as a production reverse-proxy deployment, and there is no TLS termination, domain, load balancer, deployment health probe or infrastructure configuration.

### Multiple sessions and users

**Verified capability:** A Streamlit server is designed to maintain browser connections/sessions and can serve more than one browser session at the transport/UI level. `st.session_state` is per Streamlit browser session. The existing login/session implementation is therefore not a native single-window desktop restriction.

**Important limit:** LEADLIFT provisions only one administrator and shares the same underlying workspace/data. Concurrent browser sessions would be sessions for that same principal/workspace, not distinct isolated users. In-process auth throttling and database lifecycle locks are not distributed across multiple application workers. The project has no production multi-user concurrency/load test.

## 2. Intended user-facing architecture

The clarified product intent is a website accessed in a browser. Users should visit a LEADLIFT web origin (for example a future HTTPS domain) while a server-side application handles requests, authentication, business logic and durable storage. The browser is a client; it is not expected to contain the database encryption key or become the source of truth for customer/workflow data.

The existing Streamlit implementation is a browser-facing web application already. The local JSON API is an optional integration surface, not a conventional independently deployable frontend/backend pair; its loopback listener and single-admin model must not be confused with a hosted multi-tenant website. Whether to retain Streamlit or later separate a frontend/API is a product/architecture decision for a future, separately scoped milestone; a desktop rewrite is neither required nor recommended by this assessment.

## 3. Existing capabilities versus production gaps

| Area | Verified in repository | Missing or unverified for production website |
|---|---|---|
| Browser UI | Streamlit pages, forms, session state; localhost owner flow; accessible labels in sign-in widgets | Real Brave/Windows diagnosis and cross-browser visual/E2E coverage; production design-system/browser matrix |
| Listener | Loopback default; explicit opt-in warning for all-interface binding; CORS/XSRF flags passed by `run.py` | Reviewed production proxy headers, trusted origins/host validation, public TLS, proxy/Streamlit WebSocket configuration and deployment-specific security tests |
| Identity | Single-admin login; Argon2id verifier in native OS keyring; server-side auth checks | User lifecycle, multiple accounts, tenant isolation, RBAC, identity recovery, MFA/SSO policy, audit requirements and hosted identity provider integration |
| Sessions | Streamlit session state with idle/absolute timeout and credential fingerprint; logout | Production cookie/session threat assessment, secure cookie attributes/rotation validation under proxy, distributed session/revocation policy and cross-worker behavior evidence |
| Brute-force | In-process failed-login throttles by account/global counters | Distributed rate limiting, edge/WAF throttling, alerting and deliberate lockout/recovery policy. Process-local state resets on restart and is not shared across replicas |
| Database | SQLCipher file database, migrations, online encrypted backups, restore validation, process-local lock | Hosted persistent storage tested under actual platform; concurrency and crash-consistency tests; multi-instance behavior; database size/latency limits; migration coordination; restore drills |
| Keys | OS-keyring adapter, separate DB/backup key entries, fail-closed checks | Hosted keyring adapter or cloud KMS/secret manager, access policy, rotation, recovery, key backup/escrow policy, startup ordering and incident runbook |
| Operations | Rotating application log configuration, redacted exception presentation/preflight diagnostics | Central structured logs, monitoring/alerting, health/readiness endpoints, metrics, tracing, retention/access policy, on-call and incident response |
| Recovery | Encrypted backups and restore code; documented owner lifecycle | Off-host encrypted backup policy, immutable/versioned retention, tested cross-host recovery, RPO/RTO targets, key recovery and periodic drills |
| Release | pinned constraints file, Windows setup/launcher scripts, unit/AppTest coverage | Hash-locked clean production build, CI/CD, vulnerability/SBOM policy, staging, deployment rollback, migration gates and supported-runtime/hosting acceptance |

## 4. Production hosting readiness assessment

### Application/web server and reverse proxy

The current launcher uses Streamlit's own server, suitable for local owner testing. It must not be assumed suitable as an exposed, general-purpose production edge. Production should place a maintained reverse proxy or managed ingress in front of the app for TLS, host/origin handling, request size/timeouts, connection policy, security headers, access logs, and WebSocket forwarding required by Streamlit. Deploy only with a documented supported Streamlit/server configuration and version-specific verification. Do not expose the current all-interface opt-in directly to the public internet.

### HTTPS, domain and DNS

A real website needs an owned domain, DNS management, TLS certificate issuance/renewal, HTTPS-only redirects, HSTS policy after validation, secure proxy-to-app networking, and a trusted-host/origin policy. Public callbacks or email integrations need separate domain/redirect registration and secret handling. None is provisioned or configured in this repository.

### Persistence and SQLCipher

The current SQLite file and backup directories require durable storage that survives app restarts, redeployments and host replacement. A managed platform's ephemeral container filesystem is not sufficient. SQLCipher must be built/imported and tested on the deployment OS/architecture; the present Linux sandbox results and Windows wheel availability do not prove a hosted runtime build.

For a single application instance with light write volume, a local durable block volume can support an SQLite pilot if locking, fsync, backup, restore and platform storage guarantees are independently verified. Do not put SQLite/SQLCipher on an arbitrary shared/network filesystem and do not run multiple app replicas against the same SQLite file. If concurrent hosted users, higher write throughput, or horizontal scaling are requirements, assess a client/server database (commonly PostgreSQL) with a deliberate encryption-at-rest design. SQLCipher does not transparently encrypt a remote PostgreSQL database; storage/KMS encryption, network TLS, access control and backups need a new design.

### Key storage and recovery

A server process cannot assume the interactive desktop's Windows Credential Manager or an unlocked desktop keyring. Production needs a supported host service identity and secret manager/KMS integration, with least-privilege access, audited retrieval, recovery/rotation procedures, and no keys in source, logs, container images or customer tables. SQLCipher encryption is only recoverable if the key is durable and backed by a controlled recovery plan. Backup encryption-key lifecycle must be tested independently from database keys. Losing keys must fail closed; do not auto-generate replacements for existing encrypted data.

### Authentication, authorization, sessions and CSRF

The current single-admin model must be expanded before a public multi-user website: account lifecycle, per-user identity, tenant boundaries, role and record checks, secure administrative recovery, session revocation and audit coverage. Choose hosted identity/SSO or implement identity security through a separately reviewed design. Review Streamlit's session cookie behavior behind the actual proxy and confirm secure, HttpOnly, SameSite, domain/path and expiry semantics supported by the selected version. Keep CSRF and origin protections enabled and test them through the proxy; do not assume a local `localhost` result proves origin safety.

Rate limiting must exist at the edge and/or in shared persistent infrastructure as well as at application identity boundaries. Current Python dictionaries are process-local and insufficient for multiple workers. Define IP/account throttling, abuse monitoring, safe lockout, and admin recovery without allowing account enumeration.

### Configuration, secrets and data protection

Separate validated non-secret config from secrets. Use a deployment secret store and service identity for DB keys, auth/SSO secrets, integration credentials and signing keys. Restrict environment variables to non-secret configuration where possible; if platform secret injection uses environment variables, document process exposure and rotation constraints. Redact all sensitive fields, set least-privilege filesystem access, and define data retention/deletion/export, privacy notice, breach response and customer-data residency policies.

### Backups, logging and migrations

Set measurable recovery point and recovery time objectives. Back up off-host, encrypted, access-controlled and versioned; monitor backup completion; regularly restore into an isolated environment and verify SQLCipher integrity plus application-level records. Ensure restore can retrieve the correct keys without sharing the production app identity more broadly than required.

Centralize structured logs and operational metrics without recording credentials, raw customer content or AI/provider payloads. Add liveness/readiness checks that do not leak secrets or trigger DB mutations, error-rate/latency/backup alerts, operator access controls, retention and incident procedures.

Database migrations must be versioned, tested against production-sized copies, serialized to one deployment task, and gated before app rollout. Define backward-compatible rollout where needed and maintain tested rollback/forward-fix procedures. Schema downgrade should not be assumed safe. Preserve a pre-migration backup and verify key availability before migration.

## 5. Hosting approaches

Costs below are relative operational factors, not vendor quotes; actual pricing depends on region, RAM/CPU, durable storage, backups, egress, support and traffic. No services were purchased or provisioned.

| Consideration | Conventional VPS | Managed application/container platform |
|---|---|---|
| Operational complexity | Higher: OS patching, firewall, reverse proxy, TLS automation, runtime, service manager, monitoring, disk, backups and incident response are the team's responsibility | Lower for host patching/ingress/autoscaling, but app/runtime compatibility, data persistence, secret policy and recovery remain the team's responsibility |
| Security responsibilities | Full control and full burden: harden OS/SSH, least privilege, firewall, patch cadence, intrusion monitoring, TLS, backup access and incident response | Shared responsibility: provider secures platform layer; LEADLIFT team must secure app/auth/config/data, review provider controls and configure private network/identity/retention correctly |
| Durable database | Local attached block volume is possible and understandable for a single instance; disk snapshots/backups and host replacement must be planned. Do not share SQLite file across hosts | Must confirm persistent volume availability, lifecycle, filesystem/locking guarantees, region, backup and restore. Many serverless/ephemeral containers lose local files and are unsuitable without an external DB |
| SQLCipher | Linux build can be controlled and tested, but platform-specific library/build maintenance is ours | Native binary compatibility and buildpack/container support must be confirmed. A platform that disallows required native libs or persistent disk is not suitable without changes |
| Encryption keys | Could use a host KMS/secret agent or carefully permissioned key file, but OS keyring and rotation/recovery need operator design | Platform secret manager/KMS integration may be available; confirm service identity, startup access, audit trail, rotation and restore-day key retrieval. Desktop Credential Manager is not a cloud key store |
| Cost implications | Often a predictable base VM/storage bill; staff time and backup/monitoring tools are additional, and redundancy increases cost | May reduce ops time but charges can vary by compute, storage, egress, managed DB/KMS, backups and logs; cost can rise with idle resources/scaling. Obtain quotes before decision |
| Maintainability | Flexible and portable if provisioned with infrastructure-as-code, but needs Linux/server expertise and disciplined patching | Easier routine deploy/rollback and managed TLS when supported; platform lock-in and proprietary persistence/secret APIs can complicate migration |
| Fit for current code | Plausible controlled single-instance pilot only after hardening and acceptance; no current internet exposure | Plausible if a specific platform supports Streamlit/WebSockets, required Python/SQLCipher native package, durable storage and a proper KMS. Evaluate concrete platform, not generic marketing claims |

## 6. Recommended target architecture (proposal, not implemented)

1. **Browser client → HTTPS domain → managed TLS ingress/reverse proxy → private application service.** Keep the Python app private to ingress, enforce HTTPS, trusted hosts/origins and WebSocket forwarding. Do not expose direct Streamlit port to the public network.
2. **Authentication boundary.** Adopt a reviewed hosted identity or secure account service with individual principals, MFA/SSO policy as appropriate, session controls and account recovery. Add tenant-aware authorization in service/data boundaries before onboarding multiple businesses. Maintain a single-user mode locally where required.
3. **Application runtime.** Use a pinned and reproducibly built CPython runtime in a non-root container/service identity, read-only code filesystem, minimal OS packages, resource/time limits and deployment health checks. Keep Windows local owner setup for development/acceptance.
4. **Data store.** Near term, one instance plus durable block volume may be evaluated for an isolated pilot. Before multi-instance growth, move to a managed client/server relational DB and explicitly decide at-rest, in-transit, backup and key controls. Never share SQLite over a generic network filesystem.
5. **Secrets and encryption.** Use a host cloud KMS/secret manager with least-privilege workload identity; build a production key-management adapter and recovery/rotation runbooks. Do not map Windows Credential Manager code to a hosted server or silently use plaintext.
6. **Operations.** Infrastructure-as-code, CI quality/security gates, staging, database migration job, versioned off-host backups, tested restore, monitoring/alerting, central redacted logs and documented incident/rollback procedures.
7. **Scale posture.** Start with one app instance until shared session state, global throttling, database transactions, idempotency and deployment concurrency are proven. Add replicas only after database and distributed session/rate-limit architecture is appropriate.

Whether Streamlit remains the long-term frontend is a separate product decision. A conventional frontend/API split may be appropriate if the product needs richer browser UX, independent API clients or mature multi-tenant workflows; it is not necessary merely to make LEADLIFT a website, because the current interface is already browser-served.

## 7. Migration and deployment phases

| Phase | Work | Gate before next phase |
|---|---|---|
| 0. Preserve local workflow | Keep `scripts/setup_windows.ps1`, `scripts/run_windows.ps1`, `scripts/verify_windows_keyring.py`, localhost binding and current key protections. Complete Windows owner tests with synthetic data. | Clean setup, Windows Credential Manager cross-process test, DB/backup restore, sign-in/logout and workflow verification. |
| 1. Product/security requirements | Decide single-user private website vs multi-user SaaS, tenant/data model, residency, identity policy, uptime, RPO/RTO, privacy and audit scope. Threat model Streamlit/proxy/browser/session. | Approved architecture/security requirements and explicit user/tenant authorization model. |
| 2. Hosted technical proof | In isolated non-public staging, test selected Linux CPython image, SQLCipher package, KMS/secret access, persistent storage, Streamlit WebSockets, HTTPS proxy, trusted hosts, CSRF, resource limits and failure handling. | Evidence for cold restart, host replacement, backup restore, key recovery and security scan; no customer data. |
| 3. Production foundations | Implement hosted key provider, individual authentication and authorization, shared rate limiting/session policy as needed, central redacted telemetry, monitoring, deployment automation and migrations. | Independent code/security review; penetration/threat-model actions closed; recovery drill and rollbacks pass. |
| 4. Data architecture | For a single-tenant pilot, verify one-instance durable SQLCipher volume; for concurrency/multiple tenants, migrate to managed server DB with tested encryption and data migration. | Tested migration/rollback on synthetic copy; concurrent load, locking and restore gates pass. |
| 5. Controlled private pilot | Deploy behind HTTPS, private ingress/access policy, synthetic or explicitly approved limited pilot data, backups and on-call coverage. No public self-registration by default. | Operational SLO and security acceptance over a defined observation period. |
| 6. Broader release | Domain/DNS, user support and privacy terms, abuse response, scaling, billing/cost controls, external integrations and data lifecycle. | Separate release/production acceptance decision; not authorized by this document. |

## 8. Operational complexity estimate

Qualitative estimate, assuming the current Streamlit application is retained:

- **Local Windows owner testing:** low-to-moderate operator effort; one workstation, local service, local encrypted file and user-scoped Credential Manager. Current scripts support preparation, but Windows acceptance is still required.
- **Private single-instance hosted pilot:** moderate-to-high engineering and ongoing operations. Requires one Linux service, TLS ingress, durable volume, host key management, monitoring/backups, update/migration process and a single-operator access policy. This does not create multi-user SaaS capability.
- **Production multi-user website:** high complexity. Requires new identity/account lifecycle and tenant-aware authorization, shared abuse/session controls, production key management and recovery, durable server database decision, privacy/legal operations, tested restore/rollbacks, monitoring/on-call, capacity/cost controls and security assessment. The present codebase is not production-ready for that deployment model.

No time or currency estimates are asserted without user/tenant requirements, traffic targets, region, vendor choice and operations staffing.

## 9. Outstanding blockers

### Verified gaps from repository review

- The current authentication and authorization model supports a single administrator only; there are no separate user accounts, tenant isolation or staff roles.
- OS-native keyring assumptions are for local platforms; no production server KMS/secret-manager adapter or hosted key recovery design exists.
- SQLite/SQLCipher is file-backed; locks are process-local. Multi-instance shared-database safety is not established.
- Current launcher is a local Streamlit launch, not an approved internet-facing deployment. TLS/proxy/domain/DNS infrastructure is absent.
- Auth throttling and database locks are in-process; they are not shared or distributed.
- There is no verified production session/cookie configuration through a reverse proxy, no hosted CSRF/origin assessment, and no production rate limiting.
- The current constraints file is not a hash lock; supported-runtime clean install and hosted native SQLCipher build remain gates.
- Backups/key recovery, centralized monitoring/alerting, migrations, deployment rollback and operational runbooks need production-specific verification.

### Environment/platform evidence not yet supplied

- Windows owner run and Brave sign-in verification remain separate, pending owner evidence; this assessment does not imply they passed.
- No Linux hosted environment, KMS integration, persistent volume, production proxy, domain or DNS was provisioned or tested.
- No load/concurrency, penetration, cross-tenant isolation, disaster-recovery or production-scale backup drill was performed.

## 10. Scope and source pointers

This document changes no application runtime, hosting configuration, authentication mechanism, database path, network binding or Windows tooling. It recommends no purchase or public deployment. The existing Windows scripts remain useful for local development, owner acceptance, database maintenance and platform-specific keyring validation.

Related code: `run.py`, `leadlift/ui.py`, `leadlift/auth.py`, `leadlift/key_management.py`, `leadlift/db.py`, `leadlift/restore.py`, `leadlift/preflight.py`, `pyproject.toml`, `requirements-lock.txt`, `scripts/run_windows.ps1`, and `scripts/setup_windows.ps1`. Related policy docs include `docs/ARCHITECTURE_DEPLOYMENT.md`, `docs/KEY_MANAGEMENT_AND_ENCRYPTION.md`, `docs/DATABASE_LIFECYCLE_AND_RECOVERY.md`, `docs/RUNTIME_AND_DEPENDENCY_POLICY.md`, and `docs/RELEASE_ACCEPTANCE_REPORT.md`.
