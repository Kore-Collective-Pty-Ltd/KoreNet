#!/usr/bin/env python3
"""
Read-only Investec account probe — answers three bank-side questions:

  1. Does the KoreNet Investec credential authenticate at all?
     (POST /identity/v2/oauth2/token)
  2. Which accounts are visible to that credential?
     (GET /za/pb/v1/accounts)
  3. Do the "infinity" account numbers and nostro 50023258486 exist
     under it, and what balances do they hold?
     (GET /za/pb/v1/accounts/{id}/balance)

READ-ONLY: OAuth token request + GET calls only. No payment, write,
or mutation endpoint is called. Results are printed to stdout only.

Credential resolution order (first non-empty wins):
  env INVESTEC_CLIENT_ID / INVESTEC_CLIENT_SECRET / INVESTEC_API_KEY
  then files under --secrets-dir (default /mnt/bank-secrets), which is
  where the CSI SecretProviderClass mounts koreconfigsa secrets for the
  bank-ledger-puller (file names match the env var names).

Placeholder values (REPLACE_ME, CHANGEME, empty) are treated as UNSET —
same fail-closed convention as the ledger puller.

Usage:
  python Scripts/probe_investec_accounts_readonly.py
  python Scripts/probe_investec_accounts_readonly.py --also-check 7795487888 7778979940
  python Scripts/probe_investec_accounts_readonly.py --targets-file infinity_accounts.txt
"""

from __future__ import annotations

import argparse
import base64
import json
import os
import sys
from typing import Optional

try:
    import requests
except ImportError:
    sys.stderr.write("requests is required: pip install requests\n")
    sys.exit(2)

AUTH_URL = os.environ.get(
    "INVESTEC_AUTH_URL", "https://openapi.investec.com/identity/v2/oauth2/token"
)
API_BASE = os.environ.get(
    "INVESTEC_API_BASE", "https://openapi.investec.com/za/pb/v1"
).rstrip("/")

PLACEHOLDERS = {"", "REPLACE_ME", "CHANGEME", "TODO", "<unset>"}

# Accounts this probe always looks for: the disputed nostro plus the
# registry entries the puller already knows.
ALWAYS_CHECK = {"50023258486"}


def _cred(env_name: str, secrets_dir: Optional[str]) -> str:
    val = (os.environ.get(env_name) or "").strip()
    if val and val.upper() not in PLACEHOLDERS:
        return val
    if secrets_dir:
        path = os.path.join(secrets_dir, env_name)
        try:
            with open(path, "r", encoding="utf-8") as fh:
                val = fh.read().strip()
        except OSError:
            return ""
        if val.upper() not in PLACEHOLDERS:
            return val
    return ""


def _token(client_id: str, client_secret: str, api_key: str) -> str:
    """Investec OAuth: client_credentials. Primary path is HTTP Basic +
    x-api-key per Investec's public spec; falls back to creds in the form
    body (the shape the repo's connector uses)."""
    basic = base64.b64encode(f"{client_id}:{client_secret}".encode()).decode()
    attempts = [
        (
            {
                "Authorization": f"Basic {basic}",
                "x-api-key": api_key,
                "Content-Type": "application/x-www-form-urlencoded",
            },
            {"grant_type": "client_credentials", "scope": "accounts"},
        ),
        (
            {"x-api-key": api_key, "Content-Type": "application/x-www-form-urlencoded"},
            {
                "grant_type": "client_credentials",
                "client_id": client_id,
                "client_secret": client_secret,
                "scope": "accounts",
            },
        ),
    ]
    last = "no attempt made"
    for headers, form in attempts:
        try:
            r = requests.post(AUTH_URL, data=form, headers=headers, timeout=15)
        except requests.RequestException as exc:
            last = f"transport error: {exc}"
            continue
        if r.ok:
            tok = (r.json() or {}).get("access_token", "")
            if tok:
                return tok
            last = "200 but empty access_token"
        else:
            last = f"HTTP {r.status_code}: {r.text[:300]}"
    raise RuntimeError(f"Investec OAuth failed — {last}")


def _get(path: str, token: str, api_key: str) -> dict:
    r = requests.get(
        f"{API_BASE}{path}",
        headers={
            "Authorization": f"Bearer {token}",
            "x-api-key": api_key,
            "Accept": "application/json",
        },
        timeout=15,
    )
    body: dict
    try:
        body = r.json()
    except ValueError:
        body = {"raw": r.text[:500]}
    return {"status": r.status_code, "ok": r.ok, "body": body}


def main() -> int:
    ap = argparse.ArgumentParser(description="Read-only Investec account probe")
    ap.add_argument("--secrets-dir", default=os.environ.get("BANK_SECRETS_DIR", "/mnt/bank-secrets"))
    ap.add_argument("--also-check", nargs="*", default=[], help="extra account numbers to look for / balance-probe")
    ap.add_argument("--targets-file", help="file with one account number per line")
    args = ap.parse_args()

    client_id = _cred("INVESTEC_CLIENT_ID", args.secrets_dir)
    client_secret = _cred("INVESTEC_CLIENT_SECRET", args.secrets_dir)
    api_key = _cred("INVESTEC_API_KEY", args.secrets_dir)

    print("== Investec read-only account probe ==")
    print(f"auth endpoint : {AUTH_URL}")
    print(f"api base      : {API_BASE}")
    print(f"credentials   : client_id={'SET' if client_id else 'UNSET'} "
          f"client_secret={'SET' if client_secret else 'UNSET'} "
          f"api_key={'SET' if api_key else 'UNSET'}")

    if not client_id or not client_secret:
        print("\nFAIL-CLOSED: no usable Investec OAuth credential found "
              "(env or secrets dir). Nothing queried.")
        return 2

    # 1) Auth
    try:
        token = _token(client_id, client_secret, api_key)
    except RuntimeError as exc:
        print(f"\nAUTH: FAIL — {exc}")
        print("Verdict: credential not live at Investec. No account "
              "visibility; treat registry/pairing claims as unproven.")
        return 1
    print("\nAUTH: PASS — OAuth token issued")

    # 2) Enumerate accounts visible to this credential
    res = _get("/accounts", token, api_key)
    if not res["ok"]:
        print(f"\n/accounts: HTTP {res['status']} — {res['body']}")
        print("Verdict: authenticated but account list inaccessible. "
              "The credential may be consented to a different surface.")
        return 1

    accounts = ((res["body"].get("data") or {}).get("accounts")) or []
    print(f"\n/accounts: {len(accounts)} account(s) visible to this client")
    visible_numbers = {}
    for a in accounts:
        num = str(a.get("accountNumber") or a.get("accountId") or "")
        visible_numbers[num] = a
        print(f"  - {num}  {a.get('accountName','')} "
              f"({a.get('productName','')}) ref={a.get('referenceName','')}")

    # 3) Target checks
    targets = set(ALWAYS_CHECK) | {t.strip() for t in args.also_check if t.strip()}
    if args.targets_file:
        try:
            with open(args.targets_file, encoding="utf-8") as fh:
                targets |= {ln.strip() for ln in fh if ln.strip() and not ln.startswith("#")}
        except OSError as exc:
            print(f"\ntargets file unreadable: {exc}")

    print("\n== Target account checks ==")
    nostro_seen = False
    for t in sorted(targets):
        if t in visible_numbers:
            aid = str(visible_numbers[t].get("accountId") or t)
            bal = _get(f"/accounts/{aid}/balance", token, api_key)
            if bal["ok"]:
                d = bal["body"].get("data") or {}
                print(f"  {t}: VISIBLE + balance current={d.get('currentBalance')} "
                      f"available={d.get('availableBalance')} ccy={d.get('currency')}")
            else:
                print(f"  {t}: VISIBLE but balance HTTP {bal['status']}")
            if t == "50023258486":
                nostro_seen = True
        else:
            # Not enumerated — try a direct balance probe anyway (harmless GET);
            # a 404/403 confirms it is not addressable by this credential.
            bal = _get(f"/accounts/{t}/balance", token, api_key)
            if bal["ok"]:
                d = bal["body"].get("data") or {}
                print(f"  {t}: not in /accounts list but direct balance OK — "
                      f"current={d.get('currentBalance')} {d.get('currency')}")
                if t == "50023258486":
                    nostro_seen = True
            else:
                print(f"  {t}: NOT visible (HTTP {bal['status']}) — "
                      f"not linked to this client")

    print("\n== Verdict ==")
    if nostro_seen:
        print("50023258486 is addressable by THIS credential — consistent with "
              "a Kore-Collective-owned Investec account. The Investec channel "
              "(balance read + human placement) is viable pending a funded balance.")
    else:
        print("50023258486 is NOT visible to this credential — consistent with "
              "the bank_profiles.py claim of Citi (CITIUS33) ownership, or an "
              "account on a different Investec surface. Instruction path would "
              "run through the owner (Citi), not the KoreNet Investec client.")
    print("(Absence from /accounts does not prove the account does not exist — "
           "only that this client cannot see it.)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
