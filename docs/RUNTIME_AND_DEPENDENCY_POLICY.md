# Runtime and dependency policy

## Python runtime

`pyproject.toml` declares `requires-python = ">=3.11.5"`; README and the package manifest also specify that minimum. A runtime is acceptable only if CPython meets that version and its actual `ssl`, `zlib`, `sqlite3`, SQLCipher and other required module imports work. An executable version string alone is not sufficient. `leadlift.preflight` checks Python minimum, standard-library modules, required imports and an encrypted SQLCipher create/reopen/integrity round trip before launch.

Runtime provisioning from an official distribution, checksum verification and isolated clean installation are not yet implemented. The sandbox lacks outbound access to the GitHub release asset host required by the identified standalone CPython build; do not lower the minimum or use the incomplete interpreter.

## Dependency sources

- `pyproject.toml` is the package metadata source for direct runtime dependencies and optional `browser`, `gmail`, `ai` and `dev` extras.
- `requirements-lock.txt` currently supplies pinned constraints for the tested Linux package set. SoupSieve is pinned to 4.0.0 to address the advisory affecting 3.0.2; the package metadata requires Python >=3.11.5.
- The constraints file is not a hash lock and does not yet constitute a resolver-verified installation for the supported runtime. It must not be described as a fully reproducible lock.
- Keep dependency changes minimal, ensure optional extras remain optional, and align the final lock with `pyproject.toml` before release.

## Auditing

The current evidence `docs/evidence/pip-audit.json` is a declared-pin audit with `pip-audit --no-deps --disable-pip`; it detects advisories for the enumerated exact versions but does not resolve or install the dependency closure. A complete acceptance audit must run in a clean supported CPython environment after successful dependency resolution, include all optional extras shipped/enabled in the release, and archive exact resolver/audit output. `pip check` in the existing CPython 3.11.2 environment is not clean-install evidence.
