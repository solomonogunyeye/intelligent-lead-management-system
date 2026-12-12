# ADR 0001: LEADLIFT deployment and verification architecture

- Status: Accepted for implementation; platform acceptance remains unverified
- Date: 2026-12-09
- Decision owners: LEADLIFT maintainers

## Context

The repository is a Streamlit application with a single provisioned administrator, SQLCipher persistence, OS-keyring credentials, optional browser extraction and optional integrations. It is not a multi-user service and does not implement per-record ownership. The current sandbox has CPython 3.11.2, an incomplete 3.11.18 interpreter, no functioning Secret Service and no Playwright Chromium. A test suite can pass here but cannot establish supported-runtime, real-keyring, browser or release acceptance.

Existing README documentation names Windows Credential Manager, macOS Keychain and Linux Secret Service. The repository does not contain clean-platform acceptance evidence for any of them. Therefore these are integration candidates, not presently verified deployment claims.

## Decisions

1. **Deployment model.** LEADLIFT remains a local, single-operator desktop/workspace application. The administrator has access to all local records. Multi-user tenancy, staff roles and record ownership are explicitly out of scope. A remote-hosted deployment is unsupported unless separately fronted by a verified authenticated proxy and reviewed deployment configuration.
2. **Platform claims.** Do not label Windows, macOS or Linux as release-verified until that platform passes clean installation, keyring lifecycle and operational smoke checks. Maintain explicit platform adapters behind a key-management contract. Platform support is a release matrix, not an inference from Python portability.
3. **Runtime.** The declared CPython minimum remains `>=3.11.5`; do not lower it to accommodate this sandbox. Runtime provisioning must use an official, complete CPython distribution with independently verified SHA-256, then an isolated environment and exact dependency lock. The sandbox cannot download GitHub release assets redirected to a blocked host, so runtime provisioning and clean installation remain an external release-environment gate.
4. **Dependencies.** `pyproject.toml` defines runtime and optional extras; the lock/constraints file pins resolved packages. The existing constraints file lacks hashes and a resolver-backed supported-runtime install. No current audit result substitutes for those checks. Introduce a single hash-bearing lock only when it can be generated and verified in a supported runtime; avoid maintaining parallel authoritative locks.
5. **Key management.** OS keyring is mandatory. The application must identify and test a permitted native backend, never use plaintext fallback, and refuse reinitialization where an existing encrypted database has no retrievable key. Temporary preflight keyring probes must be random, short-lived and deleted; actual DB keys remain persistent OS keyring entries.
6. **Preflight.** Before DB initialization or UI launch, run safe checks for Python minimum, required imports, SQLCipher encryption/reopen/integrity, writable data location and OS keyring backend read/write/delete. Report READY, READY WITH OPTIONAL LIMITATIONS, BLOCKED or UNSAFE using secret-free diagnostics. Browser dependencies are optional unless browser extraction is enabled.
7. **Application listener.** Default to IPv4 loopback. Binding all interfaces requires explicit deployment opt-in and a warning; it does not convert this single-user application into a supported multi-user server.
8. **Browser and release verification.** Pin Playwright and provision its matching Chromium in an independent verification runner. Release acceptance requires real OS keyring, clean extracted archive install, browser workflows, database-backed E2E, screenshots and exact-source evidence. Mocks and AppTest remain unit/integration aids only.
9. **Data locations.** Do not migrate existing paths or move databases as part of this remediation without an explicit migration/rollback plan. Installation and user-data location policy remains a follow-up architecture task before a platform installer is accepted.
10. **Privileges and offline behavior.** The application process should run as the normal user without elevation; OS package installation/keyring service provisioning may require host administrator assistance. Core customer/inquiry operations should work offline after installation; URL extraction and configured external channel/AI integrations are optional and require network access. No external communication is automatically sent by draft/template functions.

## Consequences and remaining decisions

- This ADR resolves the service model and secure startup posture, but does not claim platform support or release readiness.
- A per-user installer/runtime manager and user-data migration plan still need implementation and clean-platform testing.
- The Sandbox's allowed outbound hosts omit `release-assets.githubusercontent.com`, the asset host needed by the official CPython standalone archive. An authorized build runner or host-provisioned runtime is required.
- Linux real-keyring acceptance requires session DBus plus an unlocked persistent Secret Service. Windows Credential Manager and macOS Keychain require separate runner checks before those platforms are claimed.
