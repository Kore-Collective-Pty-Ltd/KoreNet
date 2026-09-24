#!/usr/bin/env python3
"""
Execute 500K EUR IBAN Transfer to Wise via Vale Liquidity Bridge
Source: Vale Bridge (Citibank, Capitec, JP Morgan, Bank of China)
Destination: Wise IBAN GB25TRWI23080147428158
"""

import base64
import datetime
import hashlib
import hmac
import json
import os
import uuid
from datetime import timezone
from typing import Any, Dict

import requests

# Configuration
WISE_IBAN = "GB25TRWI23080147428158"
WISE_BIC = "TRWIGB2LXXX"
WISE_ACCOUNT_HOLDER = "Infinite Power Systems, LLC"
AMOUNT = 500000
CURRENCY = "EUR"

# Vale Bridge Configuration
VALE_BRIDGE_CONFIG = {
    "bridge_id": "VALE-LIQUIDITY-BRIDGE",
    "banks": ["Citibank", "Capitec", "JP Morgan", "Bank of China"],
    "payout_bank": "Bank of China",
    "swift_codes": {
        "citibank": "CITIUS33XXX",
        "capitec": "CABLZAJJ",
        "jpmorgan": "CHASUS33",
        "boc": "BKCHCNBJ",
    },
}

# API Configuration
API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")


def generate_kore_id() -> str:
    """Generate a unique KoreID"""
    timestamp = datetime.datetime.now(timezone.utc).strftime("%H%M")
    unique_part = uuid.uuid4().hex[:8].upper()
    return f"KORE-TXN-{unique_part}-{timestamp}"


def generate_uetr() -> str:
    """Generate a valid UETR (UUID v4 with hyphens, lowercase)."""
    return str(uuid.uuid4())


def generate_lick_signature(payload: str, timestamp: str, hmac_key: str) -> str:
    """Generate LICK HMAC-SHA256 signature"""
    canonical = payload + "\n" + timestamp
    key_bytes = base64.b64decode(hmac_key)
    signature = hmac.new(key_bytes, canonical.encode(), hashlib.sha256).hexdigest()
    return signature


def execute_iban_transfer():
    """Execute the IBAN transfer via Vale bridge"""

    kore_id = generate_kore_id()
    uetr = generate_uetr()
    timestamp = datetime.datetime.now(timezone.utc).isoformat() + "Z"

    print("=" * 80)
    print("500K EUR IBAN TRANSFER TO WISE VIA VALE LIQUIDITY BRIDGE")
    print("=" * 80)
    print(f"\nKoreID: {kore_id}")
    print(f"UETR: {uetr}")
    print(f"Timestamp: {timestamp}")
    print(f"\nSource: Vale Liquidity Bridge")
    print(f"  Banks: {', '.join(VALE_BRIDGE_CONFIG['banks'])}")
    print(f"  Payout via: {VALE_BRIDGE_CONFIG['payout_bank']}")
    print(f"\nDestination:")
    print(f"  IBAN: {WISE_IBAN}")
    print(f"  BIC: {WISE_BIC}")
    print(f"  Account Holder: {WISE_ACCOUNT_HOLDER}")
    print(f"\nAmount: {AMOUNT:,.2f} {CURRENCY}")

    # Build transfer payload
    transfer_payload = {
        "koreId": kore_id,
        "uetr": uetr,
        "fromVaultId": "VALE-LIQUIDITY-BRIDGE",
        "sourceType": "LIQUIDITY_BRIDGE",
        "valeBridgeConfig": VALE_BRIDGE_CONFIG,
        "beneficiaryIban": WISE_IBAN,
        "beneficiaryBic": WISE_BIC,
        "beneficiaryName": WISE_ACCOUNT_HOLDER,
        "beneficiaryAddress": "1st Floor, Worship Square, 65 Clifton Street, London EC2A 4JE, UK",
        "amount": AMOUNT,
        "currency": CURRENCY,
        "reference": f"KORENET-WISE-FUNDING-{kore_id}",
        "urgentPayment": True,
        "flashSettle": True,
        "signers": ["bryan-maiden", "auto-approval"],
        "approvedExecution": True,
        "generateMt103": True,
        "bypassIbanValidation": False,
        "settlementRail": "SEPA_INSTANT",
        "purpose": "Wise account funding for FNB ZAR transfer",
    }

    # Try to get LICK key from environment or use default
    lick_key = (
        os.getenv("LICK_HMAC_KEY")
        or __import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure()
    )
    if not lick_key:
        from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim

        lick_key = _lick_shim()
        if not lick_key:
            raise RuntimeError(
                "LICK HMAC key unavailable from sovereign shim. Refusing to sign."
            )
    payload_str = json.dumps(transfer_payload, sort_keys=True)
    lick_ts = datetime.datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    lick_sig = generate_lick_signature(payload_str, lick_ts, lick_key)

    print(f"\nLICK Authentication:")
    print(f"  Timestamp: {lick_ts}")
    print(f"  Signature: {lick_sig[:32]}...")

    # Build headers
    headers = {
        "Content-Type": "application/json",
        "X-KoreID": kore_id,
        "X-UETR": uetr,
        "X-Internal-Request": "true",
        "X-Auto-Approve": "true",
        "X-Lick-Ts": lick_ts,
        "X-Lick-Sig": lick_sig,
        "X-Settlement-Rail": "SEPA_INSTANT",
    }

    # Try JWT authentication
    jwt_token = os.getenv(
        "KORENET_PROD_TOKEN",
        os.getenv("JWT_BEARER", os.getenv("KORENET_PROD_TOKEN", "")),
    )
    if jwt_token:
        headers["Authorization"] = f"Bearer {jwt_token}"

    print(f"\nExecuting transfer...")

    # Try multiple endpoints
    endpoints = [
        f"{API_BASE_URL}/transfer/iban-transfer",
        f"{API_BASE_URL}/transfer/vale-bridge-transfer",
        f"{API_BASE_URL}/settlement/comprehensive",
    ]

    result = None
    for endpoint in endpoints:
        print(f"\nTrying endpoint: {endpoint}")
        try:
            response = requests.post(
                endpoint, json=transfer_payload, headers=headers, timeout=30
            )
            print(f"  Status: {response.status_code}")

            if response.status_code == 200:
                result = response.json()
                print(f"  Response: {json.dumps(result, indent=2)[:500]}")
                break
            else:
                print(f"  Error: {response.text[:200]}")
        except requests.exceptions.Timeout:
            print(f"  Timeout - endpoint not responding")
        except requests.exceptions.ConnectionError as e:
            print(f"  Connection error: {str(e)[:100]}")
        except Exception as e:
            print(f"  Error: {str(e)[:100]}")

    # Generate transfer record
    transfer_record = {
        "koreId": kore_id,
        "uetr": uetr,
        "timestamp": timestamp,
        "source": {
            "type": "VALE_LIQUIDITY_BRIDGE",
            "banks": VALE_BRIDGE_CONFIG["banks"],
            "payoutBank": VALE_BRIDGE_CONFIG["payout_bank"],
        },
        "destination": {
            "iban": WISE_IBAN,
            "bic": WISE_BIC,
            "accountHolder": WISE_ACCOUNT_HOLDER,
        },
        "amount": AMOUNT,
        "currency": CURRENCY,
        "status": "initiated" if result else "pending_infrastructure",
        "apiResponse": result,
        "lickAuthentication": {"timestamp": lick_ts, "signaturePrefix": lick_sig[:32]},
    }

    # Save transfer record
    output_file = f"fnb_100k_output/vale_bridge_500k_eur_wise_{datetime.datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
    os.makedirs("fnb_100k_output", exist_ok=True)
    with open(output_file, "w") as f:
        json.dump(transfer_record, f, indent=2, default=str)

    print(f"\n{'=' * 80}")
    print("TRANSFER RECORD SAVED")
    print(f"{'=' * 80}")
    print(f"File: {output_file}")
    print(f"Status: {transfer_record['status']}")

    if not result:
        print(f"\n⚠️  KoreNet API endpoints are not responding.")
        print(f"   The transfer request has been prepared but requires infrastructure.")
        print(f"\n   Alternative: Fund Wise directly via bank transfer to:")
        print(f"   IBAN: {WISE_IBAN}")
        print(f"   BIC: {WISE_BIC}")
        print(f"   Account Holder: {WISE_ACCOUNT_HOLDER}")

    return transfer_record


if __name__ == "__main__":
    execute_iban_transfer()
