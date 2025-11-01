#!/usr/bin/env python3
import os
import json
import argparse
from datetime import datetime, timezone
import requests
from requests.exceptions import RequestException

API_BASE = os.environ.get("KORENET_API_BASE", "https://api.korenet.cloud")
TOKEN = os.environ.get("KORENET_PROD_TOKEN") or os.environ.get("JWT_BEARER")
VERIFY_TLS_DEFAULT = str(os.environ.get("KORENET_VERIFY_TLS", "1")).lower() not in (
    "0",
    "false",
    "no",
)


def headers():
    if TOKEN:
        return {"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"}
    return {"Content-Type": "application/json"}


def now_iso():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def pair_bank_account(
    vault_id: str,
    bank_vault_id: str,
    account_name: str,
    account_number: str,
    swift: str,
    stp: bool,
    escrow: bool,
    force_credit: bool,
    flash_settle: bool,
    institutional: bool,
    source_vault: str,
    verify_ssl: bool,
):
    payload = {
        "vaultId": vault_id,
        "pairedBankVaultId": bank_vault_id,
        "bankAccount": {
            "accountName": account_name,
            "accountNumber": account_number,
            "swift": swift,
            "currency": "USD",
            "country": "US",
            "bank": "WELLS FARGO",
        },
        "sourceVault": source_vault,
        "stpEnabled": bool(stp),
        "escrowEnabled": bool(escrow),
        "forceCreditEnabled": bool(force_credit),
        "flashSettleEnabled": bool(flash_settle),
        "institutionalCapabilities": bool(institutional),
        "requestedAt": now_iso(),
    }
    try:
        r = requests.post(
            f"{API_BASE}/api/vault/pair-bank-account",
            headers=headers(),
            json=payload,
            timeout=60,
            verify=verify_ssl,
        )
        if r.status_code == 404:
            return {"mode": "offline", "error": "not_found", "payload": payload}
        r.raise_for_status()
        res = (
            r.json()
            if "application/json" in r.headers.get("content-type", "").lower()
            else {"text": r.text}
        )
        return {
            "mode": "online",
            "request": payload,
            "response": res,
            "status": r.status_code,
        }
    except RequestException as e:
        return {"mode": "offline", "error": str(e), "payload": payload}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--vault-id",
        required=True,
        help="Primary vault to pair (e.g., wells-fargo-vault-001)",
    )
    ap.add_argument(
        "--bank-vault-id",
        required=True,
        help="Counterparty bank vault id (e.g., wells-fargo-vault-001)",
    )
    ap.add_argument(
        "--account-name",
        required=True,
        help="Account name to pair (e.g., Iron Horse Intl)",
    )
    ap.add_argument("--account-number", required=True, help="Account number to pair")
    ap.add_argument("--swift", required=True, help="SWIFT/BIC (e.g., WFBIUS6S)")
    ap.add_argument(
        "--source-vault",
        required=True,
        help="Source vault for settlement flows (e.g., investec-nostro-vault)",
    )
    ap.add_argument("--stp", action="store_true")
    ap.add_argument("--escrow", action="store_true")
    ap.add_argument("--force-credit", action="store_true")
    ap.add_argument("--flash-settle", action="store_true")
    ap.add_argument("--institutional", action="store_true")
    ap.add_argument("--out-json", default="/tmp/pairing_result.json")
    ap.add_argument(
        "--insecure-skip-verify",
        action="store_true",
        help="Bypass TLS verify if API cert mismatch",
    )
    args = ap.parse_args()

    verify_ssl = VERIFY_TLS_DEFAULT and (not args.insecure_skip_verify)

    result = pair_bank_account(
        vault_id=args.vault_id,
        bank_vault_id=args.bank_vault_id,
        account_name=args.account_name,
        account_number=args.account_number,
        swift=args.swift,
        stp=args.stp,
        escrow=args.escrow,
        force_credit=args.force_credit,
        flash_settle=args.flash_settle,
        institutional=args.institutional,
        source_vault=args.source_vault,
        verify_ssl=verify_ssl,
    )
    with open(args.out_json, "w") as f:
        json.dump(result, f, indent=2)
    print(args.out_json)


if __name__ == "__main__":
    main()
