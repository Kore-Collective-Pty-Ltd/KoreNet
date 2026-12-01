#!/usr/bin/env python3
"""
FNB FFC probe deposit — Kore Collective treasury -> nostro 50023258486.

Sends a minimal probe deposit from the Kore Collective FNB treasury account
(62792142095) to the disputed Investec nostro (50023258486) with an
FFC (for-further-credit) narrative. Diagnostic outcomes:

  - Rejected at the rail      -> nostro doesn't exist / isn't retail-addressable
  - Accepted, later visible   -> account is live; whose ledger shows the line
                                 identifies the owner (KoreNet puller vs Citi)
  - AG01                      -> FNB profile still lacks payment entitlement

Owner-instructed execution. Fails closed: missing creds -> no send.

Creds: env FNB_CLIENT_ID/FNB_CLIENT_SECRET or Key Vault koreconfigsa
secrets FNB-CLIENT-ID/FNB-CLIENT-SECRET (requires az login).

Usage:
  python Scripts/fnb_ffc_probe_send.py [--amount 1.00] [--dry-run]
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import uuid
from datetime import datetime, timezone

try:
    import requests
except ImportError:
    sys.stderr.write("requests required\n")
    sys.exit(2)

# W7-SCRIPTS-SWEEP: durable idempotency on the FNB EFT payment POST.
# uetr/idempotency_key are regenerated per run, so the claim keys on the
# semantic instruction (accounts + FFC target + amount) with volatile
# fields stripped from the instruction hash.
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
try:
    from payment_idempotency import PaymentGuard, record_script_decision
except ImportError:  # pragma: no cover - shared module absent
    PaymentGuard = None
    record_script_decision = None

_PAYMENT_GUARD = None


def _get_payment_guard():
    global _PAYMENT_GUARD
    if _PAYMENT_GUARD is None and PaymentGuard is not None:
        _PAYMENT_GUARD = PaymentGuard()
    return _PAYMENT_GUARD


_VOLATILE = frozenset({
    "uetr", "correlation_id", "instruction_id", "idempotency_key",
    "timestamp", "nonce", "requestId", "initiated_by",
})


def _strip_volatile(value):
    if isinstance(value, dict):
        return {k: _strip_volatile(v) for k, v in value.items()
                if str(k) not in _VOLATILE}
    if isinstance(value, list):
        return [_strip_volatile(v) for v in value]
    return value

FNB_AUTH_URL = os.environ.get(
    "FNB_AUTH_URL", "https://api.p.fnb.co.za/apigateway/oauth2/token/v2")
FNB_API_BASE = os.environ.get(
    "FNB_API_BASE", "https://api.p.fnb.co.za/apigateway").rstrip("/")

DEBTOR_ACCOUNT = "62792142095"          # Kore Collective FNB treasury
DEBTOR_BRANCH = "250655"                # FNB universal branch
CREDITOR_ACCOUNT = "50023258486"        # disputed nostro at Investec
CREDITOR_BIC = "IVESZAJJXXX"
CREDITOR_BANK = "Investec Bank Limited"
CREDITOR_NAME = "Kore Collective Pty Ltd"
FFC_TARGET = "5801050762490662"         # Kore Collective Investec treasury (registry)

VAULT = "koreconfigsa"
PLACEHOLDERS = {"", "REPLACE_ME", "CHANGEME", "TODO"}


def kv(name: str) -> str:
    try:
        out = subprocess.run(
            f'az keyvault secret show --vault-name {VAULT} --name {name} '
            f'--query value -o tsv',
            capture_output=True, text=True, timeout=30, shell=True)
        v = out.stdout.strip() if out.returncode == 0 else ""
        return "" if v.upper() in PLACEHOLDERS else v
    except Exception:
        return ""


def cred(env_name: str, kv_name: str) -> str:
    v = os.environ.get(env_name, "").strip()
    if v and v.upper() not in PLACEHOLDERS:
        return v
    return kv(kv_name)


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--amount", default="1.00")
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    cid = cred("FNB_CLIENT_ID", "FNB-CLIENT-ID")
    sec = cred("FNB_CLIENT_SECRET", "FNB-CLIENT-SECRET")
    if not cid or not sec:
        print("FAIL-CLOSED: FNB credentials unavailable")
        return 2

    uetr = str(uuid.uuid4())
    idem = f"ffc-probe-{uetr}"
    instruction_id = uuid.uuid4().hex

    # FNB-issued domestic payment contract (per KoreNet.API FnbApiService):
    # POST {base}/v1/eft/payments | /v1/payments/rtc | /v1/payments/immediate
    payload = {
        "instruction_id": instruction_id,
        "sender_account": DEBTOR_ACCOUNT,
        "beneficiary_account": CREDITOR_ACCOUNT,
        "beneficiary_name": CREDITOR_NAME,
        "amount": float(args.amount),
        "currency": "ZAR",
        "reference": f"FFC {FFC_TARGET}",
        "uetr": uetr,
        "kore_id": "KORE-COLLECTIVE-PTY-LTD",
        "correlation_id": idem,
        "initiated_by": "KORENET_API",
        "channel": "eft",
    }

    print("== FNB FFC probe ==")
    print(json.dumps({k: payload[k] for k in (
        "amount", "currency", "sender_account", "beneficiary_account",
        "reference", "uetr")}, indent=1))

    if args.dry_run:
        print("\nDRY RUN — not sent.")
        return 0

    # OAuth
    r = requests.post(FNB_AUTH_URL, data={
        "grant_type": "client_credentials",
        "client_id": cid, "client_secret": sec,
    }, timeout=15)
    if not r.ok:
        print(f"AUTH FAIL: HTTP {r.status_code} {r.text[:300]}")
        return 1
    token = r.json().get("access_token", "")
    print(f"AUTH: PASS (token issued)")

    # Send
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "X-Request-Id": idem,
        "Idempotency-Key": idem,
    }
    # W7: claim before dispatch on stable semantic payment identity.
    _guard = _get_payment_guard()
    _pid = (f"FNB-FFC-PROBE:{DEBTOR_ACCOUNT}:{CREDITOR_ACCOUNT}:"
            f"{FFC_TARGET}:{payload['amount']}:{payload['currency']}")
    _instruction = _strip_volatile(payload)
    _claimed = False
    if _guard is not None:
        try:
            _claim = _guard.claim(_pid, _instruction, channel="fnb-eft")
        except Exception as exc:
            print(f"SEND: IDEMPOTENCY_GUARD {type(exc).__name__}: {exc}")
            return 1
        if _claim.status == "duplicate":
            print("SEND: identical probe already acknowledged on a prior "
                  "run — not resubmitted")
            return 0
        if _claim.status == "indeterminate":
            print("SEND: IDEMPOTENCY_GUARD IndeterminateSubmission — "
                  "prior attempt outcome unknown; reconcile, never "
                  "auto-resubmit")
            return 1
        _claimed = True
    try:
        resp = requests.post(f"{FNB_API_BASE}/v1/eft/payments", json=payload,
                             headers=headers, timeout=30)
    except requests.RequestException as exc:
        if _claimed:
            try:
                _guard.finish(_pid, _instruction, "indeterminate",
                              detail=f"transport:{exc}")
            except Exception:
                pass
        print(f"SEND: transport failure — {exc}")
        return 1
    if _claimed:
        _code = getattr(resp, "status_code", 0) or 0
        _outcome = ("acknowledged" if 200 <= _code < 300
                    else "rejected" if 400 <= _code < 500
                    else "indeterminate")
        try:
            _guard.finish(_pid, _instruction, _outcome,
                          detail=f"HTTP {_code}")
        except Exception:
            pass

    result = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "endpoint": f"{FNB_API_BASE}/v1/eft/payments",
        "uetr": uetr,
        "idempotency_key": idem,
        "instruction_id": instruction_id,
        "payload": payload,
        "http_status": resp.status_code,
        "response": None,
    }
    try:
        result["response"] = resp.json()
    except ValueError:
        result["response"] = resp.text[:1000]

    out_path = f"ffc_probe_result_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
    with open(out_path, "w", encoding="utf-8") as fh:
        json.dump(result, fh, indent=2)

    print(f"\nSEND: HTTP {resp.status_code}")
    print(json.dumps(result["response"], indent=1)[:2000])
    print(f"\nevidence -> {out_path}")

    if resp.ok:
        if record_script_decision is not None:
            record_script_decision(
                scope=f"FNB-FFC-PROBE:{_pid}",
                decision="accept_for_purpose",
                rule_id="FNB_EFT_SUBMISSION",
                evidence_ref=f"fnb-response:{resp.status_code}",
                next_authorised_action=(
                    "watch ledger puller + bank statements for the FFC "
                    "credit line — gateway acceptance is transport "
                    "evidence only, not settlement evidence"),
                service="fnb_ffc_probe_send",
            )
        print("ACCEPTED by FNB gateway — watch the ledger puller for the "
              "nostro credit line, and Investec/FNB statements for the FFC leg.")
        return 0
    print("REJECTED at FNB — see response code above (AG01 = no payment "
          "entitlement; 404/422 = endpoint/shape; 403 = cert/scope).")
    return 1


if __name__ == "__main__":
    sys.exit(main())
