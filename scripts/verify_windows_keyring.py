"""Explicit Windows Credential Manager cross-process smoke test.

This writes only a temporary random test item, verifies a separate Python
process can retrieve it, then deletes and verifies removal. It does not inspect
or print LEADLIFT keys or customer data.
"""
from __future__ import annotations

import hashlib
import os
import secrets
import subprocess
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT))

from leadlift.key_management import get_secure_backend, is_backend_for_platform


def main() -> int:
    if sys.platform != "win32":
        print("BLOCKED: this verification requires Windows Credential Manager.")
        return 2

    backend = get_secure_backend()
    if not is_backend_for_platform(backend, "Windows"):
        print("BLOCKED: the selected keyring is not the Windows Credential Manager backend.")
        return 1

    service = "LEADLIFT_WINDOWS_VERIFY"
    name = "probe-" + secrets.token_urlsafe(18)
    value = secrets.token_hex(32)
    expected_digest = hashlib.sha256(value.encode("ascii")).hexdigest()
    env = os.environ.copy()
    env.update({
        "LEADLIFT_VERIFY_SERVICE": service,
        "LEADLIFT_VERIFY_NAME": name,
        "LEADLIFT_VERIFY_SHA256": expected_digest,
    })
    child_code = (
        "import hashlib,os,sys,keyring; "
        "from leadlift.key_management import get_secure_backend; "
        "v=get_secure_backend().get_password(os.environ['LEADLIFT_VERIFY_SERVICE'],"
        "os.environ['LEADLIFT_VERIFY_NAME']); "
        "ok=bool(v) and hashlib.sha256(v.encode('ascii')).hexdigest()==os.environ['LEADLIFT_VERIFY_SHA256']; "
        "print('PASS' if ok else 'FAIL'); sys.exit(0 if ok else 1)"
    )
    try:
        backend.set_password(service, name, value)
        if backend.get_password(service, name) != value:
            raise RuntimeError("same-process keyring round-trip failed")
        child = subprocess.run(
            [sys.executable, "-c", child_code],
            cwd=os.getcwd(), env=env, capture_output=True, text=True, timeout=20, check=False,
        )
        if child.returncode != 0 or child.stdout.strip() != "PASS":
            raise RuntimeError("separate-process keyring retrieval failed")
    except Exception as exc:
        print(f"FAIL: Windows keyring smoke test failed ({type(exc).__name__}).")
        return 1
    finally:
        try:
            backend.delete_password(service, name)
        except Exception:
            print("UNSAFE: temporary test credential cleanup failed; remove the LEADLIFT_WINDOWS_VERIFY item from Credential Manager.")
            return 1
    if backend.get_password(service, name) is not None:
        print("UNSAFE: temporary test credential remained after deletion.")
        return 1
    print("PASS: Windows Credential Manager backend persisted a temporary credential across processes; test item removed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
