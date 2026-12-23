"""Human-operated EUR 48,250,000.00 transfer - KORE-APIH2H5B tranche 2.

Sender:    KORE COLLECTIVE PTY LTD (Revolut Business EUR account)
Receiver:  Global Infrastructure Investments Inc
           Lead Bank ABA 101019644 (Revolut US partner), acct ...09581

This script makes REAL calls to the Revolut Business API. It writes the
verbatim HTTP response to revolut_api_response_*.json - nothing else.
No simulated output is produced at any stage.

Modes:
  default / --dry-run   resolve config + build payloads, print masked
                        summary, submit NOTHING.
  --execute --confirm "I CONFIRM EUR 48250000.00 TO GII"
                        perform: locate/create counterparty -> POST /pay
  --status <tx_id>      GET /transaction/<tx_id>

Gates (see RUNBOOK.md): operator runs this themselves; bank EDD must be
pre-cleared; beneficiary account title verified directly with Lead Bank.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import uuid
from datetime import datetime, timezone

from revolut_client import (
    RevolutClient,
    RevolutConfig,
    RevolutAPIError,
    mask,
    resolve_secret,
)

OUTDIR = os.path.dirname(os.path.abspath(__file__))

CONFIRM_PHRASE = "I CONFIRM EUR 48250000.00 TO GII"

TRANSFER = {
    "amount": "48250000.00",
    "currency": "EUR",
    "reference": "KORE-APIH2H5B TRANCHE-2",
}

# Counterparty per agreement KORE-APIH2H5B. Operator MUST re-verify the
# account title directly with Lead Bank before --execute (RUNBOOK step P2).
COUNTERPARTY = {
    "company_name": "Global Infrastructure Investments Inc",
    "bank_country": "US",
    "currency": "USD",
    "account_no": "213728709581",
    "routing_number": "101019644",
    "address": {
        "street_line1": "30 N Gould St Ste R",
        "city": "Sheridan",
        "state": "WY",
        "country": "US",
        "postcode": "82801",
    },
}


def _identifiers() -> dict:
    path = os.path.join(OUTDIR, "identifiers.json")
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    ids = {
        "request_id": str(uuid.uuid4()),
        "kore_id": f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}",
        "uetr": str(uuid.uuid4()),
        "created_utc": datetime.now(timezone.utc).isoformat(),
    }
    with open(path, "w", encoding="utf-8") as f:
        json.dump(ids, f, indent=2)
    return ids


def _fail(msg: str) -> None:
    print(f"FAIL-CLOSED: {msg}")
    sys.exit(1)


def _write_response(tag: str, payload: dict) -> str:
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    path = os.path.join(OUTDIR, f"revolut_api_response_{tag}_{ts}.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2)
    return path


def _require_token(cfg: RevolutConfig, client: RevolutClient) -> None:
    if cfg.access_token:
        return
    if cfg.refresh_token and cfg.private_key_pem and cfg.client_id:
        print("no access_token; refreshing via refresh_token...")
        client.refresh()
        return
    _fail(
        "no usable token. Complete onboarding (REVOLUT_ONBOARDING.md) and set "
        "REVOLUT_ACCESS_TOKEN or REVOLUT_REFRESH_TOKEN (+ client_id/key)."
    )


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--dry-run", action="store_true", help="default; submit nothing")
    ap.add_argument("--execute", action="store_true")
    ap.add_argument("--confirm", default="")
    ap.add_argument("--status", metavar="TX_ID")
    args = ap.parse_args()

    cfg = RevolutConfig.from_env()
    ids = _identifiers()
    source_account_id = resolve_secret(
        ("REVOLUT_EUR_ACCOUNT_ID",), ("revolut-eur-account-id", "REVOLUT-EUR-ACCOUNT-ID")
    )

    print(f"env={cfg.env} base={cfg.base_url}")
    print(f"client_id={mask(cfg.client_id)} source_account={mask(source_account_id)}")
    print(f"amount={TRANSFER['amount']} {TRANSFER['currency']} ref={TRANSFER['reference']!r}")
    print(f"request_id={ids['request_id']} (idempotency key - stable per folder)")

    client = RevolutClient(cfg)

    if args.status:
        _require_token(cfg, client)
        try:
            body = client.transaction(args.status)
        except RevolutAPIError as e:
            _fail(str(e))
        print(json.dumps(body, indent=2))
        return 0

    if not args.execute:
        print("\nDRY-RUN: payloads built, nothing submitted.")
        print("counterparty payload:", json.dumps(
            {**COUNTERPARTY, "account_no": mask(COUNTERPARTY["account_no"])}, indent=2))
        print("\nNext: RUNBOOK.md -> operator --execute with confirmation phrase.")
        return 0

    if args.confirm != CONFIRM_PHRASE:
        _fail(
            f"confirmation phrase mismatch. Re-run with: --confirm \"{CONFIRM_PHRASE}\""
        )
    if cfg.env != "production":
        _fail("--execute requires REVOLUT_ENV=production")
    if not source_account_id:
        _fail("REVOLUT_EUR_ACCOUNT_ID unresolved (env or koreconfigsa:revolut-eur-account-id)")

    _require_token(cfg, client)

    try:
        cps = client.counterparties()
    except RevolutAPIError as e:
        _fail(f"counterparty list failed: {e}")

    cp_id = next(
        (c["id"] for c in cps
         if c.get("name") == COUNTERPARTY["company_name"] or
            c.get("company_name") == COUNTERPARTY["company_name"]),
        None,
    )
    if not cp_id:
        print("counterparty not found; creating...")
        try:
            created = client.create_counterparty(COUNTERPARTY)
        except RevolutAPIError as e:
            _fail(f"counterparty create failed: {e}")
        cp_id = created["id"]
        print(f"created counterparty id={cp_id}")
    else:
        print(f"existing counterparty id={cp_id}")

    try:
        result = client.pay(
            account_id=source_account_id,
            counterparty_id=cp_id,
            amount=TRANSFER["amount"],
            currency=TRANSFER["currency"],
            reference=TRANSFER["reference"],
            request_id=ids["request_id"],
        )
    except RevolutAPIError as e:
        _fail(f"/pay rejected: {e}")

    path = _write_response("pay", result)
    print(json.dumps(result, indent=2))
    print(f"\nReal API response written: {path}")
    print("Verify status via --status <transaction id> and Revolut Business UI.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
