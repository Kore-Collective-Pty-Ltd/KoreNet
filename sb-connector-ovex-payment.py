#!/usr/bin/env python3
"""R3,000,000 ZAR Standard Bank -> OVEX deposit via StandardBankConnector (pacs.008 fail-gated path).

Sender: Bryan Wayne Maiden Standard Bank Treasury acct 10277185279 (SBZAZAJJ, branch 051001)
Beneficiary: OVEX, Standard Bank acct 003273865, branch 051001
Reference: SN302432487F (OVEX unique deposit reference — goes in RmtInf/Ustrd)

Credentials:
  - OAuth + x-api-key: H2H set from k8s secret korenet-api-standardbank-credentials (default ns)
  - Cloudflare Access service token: koreconfigsa STANDARD-BANK-CF-ACCESS-*
  - LICK HMAC: UNIVERSAL_LICK_HMAC_KEY from k8s secret korenet-secrets (for X-Lick-Sig)

Usage:
  python sb-connector-ovex-payment.py auth     # OAuth only — verify creds, no payment
  python sb-connector-ovex-payment.py submit   # REAL PAYMENT — submits pacs.008 to SB
"""
import base64
import json
import os
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

REPO = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO))

from korenet_infrastructure.banking_rails.base import BankingRailType, PaymentRequest
from korenet_infrastructure.banking_rails.standard_bank_connector import (
    StandardBankConnector,
)

KORENET_API_URL = os.environ.get(
    "STANDARD_BANK_API_BASE_URL",
    "https://openbanking.standardbank.co.za/open-banking/v3.1",
)
AUTH_URL = os.environ.get(
    "STANDARD_BANK_AUTH_URL", "https://openbanking.standardbank.co.za/as/token.oauth2"
)

AMOUNT = 3_000_000.00
CURRENCY = "ZAR"
REFERENCE = "SN302432487F"

SENDER = {
    "name": "Bryan Wayne Maiden Standard Bank Treasury",
    "account": "10277185279",
    "bic": "SBZAZAJJ",
    "branch": "051001",
    "bank": "Standard Bank",
    "type": "Current Account",
}
BENEFICIARY = {
    "name": "OVEX",
    "account": "003273865",
    "bic": "SBZAZAJJ",
    "branch": "051001",
    "bank": "Standard Bank",
    "type": "Current Account",
}


import shutil

KUBECTL = (
    shutil.which("kubectl")
    or r"C:\Program Files\Docker\Docker\resources\bin\kubectl.exe"
)
AZ = shutil.which("az") or r"C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin\az.cmd"


def _kubectl_secret(ns: str, name: str, key: str) -> str:
    out = subprocess.run(
        [KUBECTL, "get", "secret", name, "-n", ns, "-o", f"jsonpath={{.data.{key}}}"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()
    return base64.b64decode(out).decode()


def _kv(secret: str) -> str:
    return subprocess.run(
        [
            AZ,
            "keyvault",
            "secret",
            "show",
            "--vault-name",
            "koreconfigsa",
            "--name",
            secret,
            "--query",
            "value",
            "-o",
            "tsv",
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()


def load_env():
    os.environ.setdefault(
        "UNIVERSAL_LICK_HMAC_KEY",
        _kubectl_secret("default", "korenet-secrets", "UNIVERSAL_LICK_HMAC_KEY"),
    )
    os.environ.setdefault(
        "STANDARD_BANK_CF_ACCESS_CLIENT_ID", _kv("STANDARD-BANK-CF-ACCESS-CLIENT-ID")
    )
    os.environ.setdefault(
        "STANDARD_BANK_CF_ACCESS_CLIENT_SECRET",
        _kv("STANDARD-BANK-CF-ACCESS-CLIENT-SECRET"),
    )


def creds() -> dict:
    return {
        "client_id": _kubectl_secret(
            "default",
            "korenet-api-standardbank-credentials",
            "StandardBankApi__H2H__ClientId",
        ),
        "client_secret": _kubectl_secret(
            "default",
            "korenet-api-standardbank-credentials",
            "StandardBankApi__H2H__ClientSecret",
        ),
        "api_key": _kubectl_secret(
            "default",
            "korenet-api-standardbank-credentials",
            "StandardBankApi__H2H__ApiKey",
        ),
        "channel": "HOST_TO_HOST",
        "fail_gated_no_fallback": True,
        "api_base_url": KORENET_API_URL,
        "auth_url": AUTH_URL,
    }


def build_request(uetr: str) -> PaymentRequest:
    return PaymentRequest(
        kore_id=f"OVEX-ZAR3M-M1-LIQUIDITY-{datetime.now(timezone.utc):%Y%m%d}",
        uetr=uetr,
        sender_name=SENDER["name"],
        sender_account=SENDER["account"],
        sender_bic=SENDER["bic"],
        sender_branch=SENDER["branch"],
        sender_bank=SENDER["bank"],
        beneficiary_name=BENEFICIARY["name"],
        beneficiary_account=BENEFICIARY["account"],
        beneficiary_bic=BENEFICIARY["bic"],
        beneficiary_branch=BENEFICIARY["branch"],
        beneficiary_bank=BENEFICIARY["bank"],
        beneficiary_account_type=BENEFICIARY["type"],
        amount=AMOUNT,
        currency=CURRENCY,
        payment_reference=REFERENCE,
        remittance_info=REFERENCE,
        rail_type=BankingRailType.SWIFT_PACS008,
        urgency="express",
        metadata={
            "purpose": "OVEX ZAR deposit — M1 KUSDv2 liquidity funding",
            "ovex_reference": REFERENCE,
            "source_vault": "STANDARD-BANK-SOVEREIGN-PERPETUAL-20251203",
        },
    )


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "auth"
    load_env()
    conn = StandardBankConnector()
    ok = conn.connect(creds())
    print(
        f"connect: ok={ok} status={getattr(conn, '_connectivity_status', '?')} "
        f"token={'yes' if getattr(conn, '_oauth_token', None) else 'no'}"
    )
    if not ok:
        sys.exit(2)
    if mode == "auth":
        print("AUTH OK — run 'submit' to dispatch pacs.008")
        return

    uetr = str(uuid.uuid4())
    req = build_request(uetr)
    print(
        f"SUBMITTING R{AMOUNT:,.2f} {CURRENCY} -> {BENEFICIARY['name']} "
        f"acct {BENEFICIARY['account']} ref {REFERENCE} uetr={uetr}"
    )
    resp = conn.initiate_payment(req)
    print(
        json.dumps(
            {
                "status": getattr(resp.status, "value", str(resp.status)),
                "rail_status": resp.rail_status,
                "rail_payment_id": resp.rail_payment_id,
                "rail_reference": resp.rail_reference,
                "status_message": resp.status_message,
                "error_code": resp.error_code,
                "error_message": (resp.error_message or "")[:800],
                "raw": {
                    k: v
                    for k, v in (resp.raw_response or {}).items()
                    if k != "pacs008_payload"
                },
            },
            indent=2,
            default=str,
        )[:4000]
    )


if __name__ == "__main__":
    main()
