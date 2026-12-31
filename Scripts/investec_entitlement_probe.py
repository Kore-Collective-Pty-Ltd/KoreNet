"""Investec Open API entitlement probe (read-only, no payment operations).

Returns TOKEN_OK only when OAuth token issuance succeeds — the signal that
Investec has re-entitled the client. Secrets resolved from Azure Key Vault
at runtime; nothing sensitive is printed.

Usage: python scripts/investec_entitlement_probe.py
Exit codes: 0 = TOKEN_OK (entitlement live), 1 = still blocked, 2 = probe error
"""

import shutil
import subprocess
import sys

import requests

AZ = shutil.which("az") or shutil.which("az.cmd")
VAULT = "koreconfigsa"


def kv(name: str) -> str:
    p = subprocess.run(
        [
            AZ,
            "keyvault",
            "secret",
            "show",
            "--vault-name",
            VAULT,
            "--name",
            name,
            "--query",
            "value",
            "-o",
            "tsv",
            "--only-show-errors",
        ],
        capture_output=True,
        text=True,
        timeout=40,
    )
    return p.stdout.strip() if not p.returncode else ""


def main() -> int:
    cid, cs, ak = (
        kv("investec-client-id"),
        kv("investec-client-secret"),
        kv("investec-api-key"),
    )
    if not all([cid, cs, ak]):
        print("PROBE_ERROR: credentials missing from Key Vault")
        return 2
    try:
        r = requests.post(
            "https://openapi.investec.com/identity/v2/oauth2/token",
            data={"grant_type": "client_credentials", "scope": "accounts"},
            auth=(cid, cs),
            headers={"x-api-key": ak},
            timeout=40,
        )
    except Exception as exc:
        print(f"PROBE_ERROR: token endpoint unreachable: {exc}")
        return 2
    if r.status_code == 200 and r.json().get("access_token"):
        scope = r.json().get("scope", "")
        has_payments = "transfer" in scope or "payment" in scope
        print(
            f"TOKEN_OK scope={scope!r} — entitlement live; payments scope present: {has_payments}"
        )
        return 0
    print(f"BLOCKED http={r.status_code} — entitlement still dead bank-side")
    return 1


if __name__ == "__main__":
    sys.exit(main())
