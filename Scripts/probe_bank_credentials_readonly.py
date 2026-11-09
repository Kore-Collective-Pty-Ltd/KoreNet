#!/usr/bin/env python3
"""
Read-only multi-bank credential probe.

For every bank credential pair staged in Key Vault (the same secret names
the bank-ledger-puller CSI mounts), attempt ONLY the OAuth client_credentials
token call against the bank's own auth endpoint (URLs taken from the repo
connectors). No accounts are read, no payments made, no writes. Prints
AUTH PASS/FAIL per bank plus credential presence.

Requires: az CLI logged in (or the env vars pre-set).

Usage:
  python Scripts/probe_bank_credentials_readonly.py [--vault koreconfigsa]
  python Scripts/probe_bank_credentials_readonly.py --env-only   # skip Key Vault
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import subprocess
import sys

try:
    import requests
except ImportError:
    sys.stderr.write("requests is required: pip install requests\n")
    sys.exit(2)

PLACEHOLDERS = {"", "REPLACE_ME", "CHANGEME", "TODO"}

# bank -> (token_url, [client_id secret names], [client_secret names], api_key names)
BANKS = {
    "FNB": (
        "https://api.p.fnb.co.za/apigateway/oauth2/token/v2",
        ["FNB-CLIENT-ID"],
        ["FNB-CLIENT-SECRET"],
        [],
    ),
    "ABSA": (
        "https://api.absa.africa/oauth2/token",
        ["ABSA-CLIENT-ID"],
        ["ABSA-CLIENT-SECRET"],
        ["ABSA-API-KEY"],
    ),
    "CAPITEC": (
        "https://api.capitecbank.co.za/oauth/token",
        ["CAPITEC-CLIENT-ID", "CAPITEC-BUSINESS-CLIENT-ID"],
        ["CAPITEC-CLIENT-SECRET", "CAPITEC-BUSINESS-CLIENT-SECRET"],
        ["CAPITEC-API-KEY", "CAPITEC-H2H-API-KEY"],
    ),
    "NEDBANK": (
        "https://api.nedbank.co.za/oauth2/token",
        ["NEDBANK-CLIENT-ID"],
        ["NEDBANK-CLIENT-SECRET"],
        ["NEDBANK-API-KEY"],
    ),
    "TYME_BANK": (
        "https://api.tymebank.co.za/oauth2/token",
        ["TYME-BANK-CLIENT-ID"],
        ["TYME-BANK-CLIENT-SECRET"],
        [],
    ),
    "BANK_ZERO": (
        "https://api.bankzero.co.za/oauth2/token",
        ["BANK-ZERO-CLIENT-ID"],
        ["BANK-ZERO-CLIENT-SECRET"],
        [],
    ),
    # STANDARD_BANK: configured identity host is NXDOMAIN (probed 2026-09-22,
    # see tests/test_no_unreachable_bank_endpoints.py). Endpoint unknown —
    # probing it is meaningless, so this leg reports 'no known endpoint'.
    "STANDARD_BANK": (
        None,
        ["STANDARD-BANK-CLIENT-ID", "STANDARD-BANK-H2H-CLIENT-ID"],
        ["STANDARD-BANK-CLIENT-SECRET", "STANDARD-BANK-H2H-CLIENT-SECRET"],
        ["STANDARD-BANK-API-KEY", "STANDARD-BANK-H2H-API-KEY"],
    ),
    "CITI": (
        "https://api.citi.com/oauth2/token",
        ["CITIBANK-CLIENT-ID"],
        ["CITIBANK-CLIENT-SECRET"],
        ["CITIBANK-API-KEY"],
    ),
    "INVESTEC": (
        "https://openapi.investec.com/identity/v2/oauth2/token",
        ["investec-client-id"],
        ["investec-client-secret"],
        ["investec-api-key"],
    ),
    # Registry banks with no connector in this repo — auth endpoint unknown.
    "AFRICAN_BANK": (
        None,
        ["AFRICAN-BANK-CLIENT-ID"],
        ["AFRICAN-BANK-CLIENT-SECRET"],
        [],
    ),
    "BIDVEST": (None, ["BIDVEST-CLIENT-ID"], ["BIDVEST-CLIENT-SECRET"], []),
    "ITHALA": (None, ["ITHALA-CLIENT-ID"], ["ITHALA-CLIENT-SECRET"], []),
}


def _az_cmd() -> list[str]:
    # On Windows az resolves to az.cmd, which subprocess can't exec without shell.
    import shutil

    found = shutil.which("az") or shutil.which("az.cmd")
    if not found:
        return ["az"]
    if found.lower().endswith(".cmd"):
        return [found]
    return [found]


def kv_secret(vault: str, name: str) -> str:
    try:
        out = subprocess.run(
            _az_cmd()
            + [
                "keyvault",
                "secret",
                "show",
                "--vault-name",
                vault,
                "--name",
                name,
                "--query",
                "value",
                "-o",
                "tsv",
            ],
            capture_output=True,
            text=True,
            timeout=30,
            shell=False,
        )
        if out.returncode != 0:
            return ""
        return out.stdout.strip()
    except Exception:
        # .cmd shims still need cmd.exe on Windows
        try:
            out = subprocess.run(
                f"az keyvault secret show --vault-name {vault} --name {name} "
                f"--query value -o tsv",
                capture_output=True,
                text=True,
                timeout=30,
                shell=True,
            )
            return out.stdout.strip() if out.returncode == 0 else ""
        except Exception:
            return ""


def env_name(secret_name: str) -> str:
    return secret_name.replace("-", "_").upper()


def resolve(secret_names, vault, env_only):
    for n in secret_names:
        v = os.environ.get(env_name(n), "").strip()
        if v and v.upper() not in PLACEHOLDERS:
            return v, env_name(n)
        if not env_only:
            v = kv_secret(vault, n)
            if v and v.upper() not in PLACEHOLDERS:
                return v, n
    return "", ""


def try_token(url, client_id, client_secret, api_key):
    attempts = [
        (
            {
                "Authorization": "Basic "
                + base64.b64encode(f"{client_id}:{client_secret}".encode()).decode()
            },
            {"grant_type": "client_credentials"},
        ),
        (
            {},
            {
                "grant_type": "client_credentials",
                "client_id": client_id,
                "client_secret": client_secret,
            },
        ),
    ]
    if api_key:
        for h, _ in attempts:
            h["x-api-key"] = api_key
    last = "no attempt"
    for headers, form in attempts:
        headers.setdefault("Content-Type", "application/x-www-form-urlencoded")
        try:
            r = requests.post(url, data=form, headers=headers, timeout=15)
        except requests.RequestException as exc:
            last = f"transport: {exc}"
            continue
        if r.ok and (r.json() or {}).get("access_token"):
            return True, f"HTTP {r.status_code} token issued"
        snippet = r.text[:160].replace("\n", " ")
        last = f"HTTP {r.status_code} {snippet}"
    return False, last


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--vault", default="koreconfigsa")
    ap.add_argument("--env-only", action="store_true")
    args = ap.parse_args()

    results = {}
    print("== Bank credential probe (auth only, read-only) ==")
    print(f"vault: {args.vault}\n")

    for bank, (url, id_names, sec_names, key_names) in BANKS.items():
        cid, cid_src = resolve(id_names, args.vault, args.env_only)
        sec, _ = resolve(sec_names, args.vault, args.env_only)
        key, _ = (
            resolve(key_names, args.vault, args.env_only) if key_names else ("", "")
        )

        if not cid or not sec:
            results[bank] = ("NO_CREDS", "no usable client_id/secret")
            print(f"{bank:14} creds=MISSING   -> skipped")
            continue
        if not url:
            results[bank] = ("NO_ENDPOINT", "no connector/auth endpoint in repo")
            print(
                f"{bank:14} creds=SET({cid_src}) but no auth endpoint known -> skipped"
            )
            continue

        ok, detail = try_token(url, cid, sec, key)
        results[bank] = ("AUTH_PASS" if ok else "AUTH_FAIL", detail)
        print(f"{bank:14} creds=SET({cid_src})  {'PASS' if ok else 'FAIL'}  {detail}")

    print("\n== Summary ==")
    for bank, (status, detail) in results.items():
        print(f"{bank:14} {status:12} {detail}")
    live = [b for b, (s, _) in results.items() if s == "AUTH_PASS"]
    print(f"\nLive credentials: {', '.join(live) if live else 'NONE'}")
    return 0 if live else 1


if __name__ == "__main__":
    sys.exit(main())
