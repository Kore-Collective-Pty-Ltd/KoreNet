#!/usr/bin/env python3
"""
Execute Emirates 19M USD via gRPC using correct IP address 4.157.37.241
"""

import hashlib
import hmac
import json
import os
import subprocess
import sys
import time
import uuid
from datetime import datetime

import requests

# Payment Configuration
AMOUNT = 19000000.00
CURRENCY = "USD"
SENDER_VAULT = "1560706447"
BENEFICIARY_NAME = "KHADIJA ISLAM PERFUME TRADING L.L.C"
BENEFICIARY_ACCOUNT = "3708501517102"
BENEFICIARY_IBAN = "AE100340003708501517102"
BENEFICIARY_BANK = "Emirates Islamic Bank (P.J.S.C)"
BENEFICIARY_SWIFT = "MEBLAEADXXX"

# CORRECT IP ADDRESS
GRPC_ENDPOINT = "4.157.37.241:443"

JWT_SECRET = os.environ["JWT_SECRET"].encode("utf-8")

print(f"\n{'='*80}")
print("EMIRATES 19M USD - gRPC PRODUCTION EXECUTION")
print(f"{'='*80}\n")


def generate_kore_id():
    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
    unique_id = str(uuid.uuid4())[:8].upper()
    return f"KORE-TXN-{timestamp}-{unique_id}"


def generate_lick_sig(body_json: str, timestamp: str) -> str:
    canonical = f"{body_json}\n{timestamp}".encode()
    return hmac.new(JWT_SECRET, canonical, hashlib.sha256).hexdigest()


kore_id = generate_kore_id()

print(f"Payment Details:")
print(f"  Amount: ${AMOUNT:,.2f} {CURRENCY}")
print(f"  KoreID: {kore_id}")
print(f"\nFrom:")
print(f"  Vault: {SENDER_VAULT}")
print(f"  Bank: Capitec Bank")
print(f"  SWIFT: CABLZAJJ")
print(f"\nTo:")
print(f"  Beneficiary: {BENEFICIARY_NAME}")
print(f"  Account: {BENEFICIARY_ACCOUNT}")
print(f"  IBAN: {BENEFICIARY_IBAN}")
print(f"  Bank: {BENEFICIARY_BANK}, Dubai")
print(f"  SWIFT: {BENEFICIARY_SWIFT}")
print(f"\nConnection: gRPC to {GRPC_ENDPOINT}")
print(f"Mode: FULL PRODUCTION (No Mock)\n")

payment_req = {
    "kore_id": kore_id,
    "amount": AMOUNT,
    "currency": CURRENCY,
    "sender_vault": SENDER_VAULT,
    "sender_bank": "Capitec Bank",
    "sender_swift": "CABLZAJJ",
    "sender_branch": "470010",
    "sender_country": "ZA",
    "beneficiary_name": BENEFICIARY_NAME,
    "beneficiary_account": BENEFICIARY_ACCOUNT,
    "beneficiary_iban": BENEFICIARY_IBAN,
    "beneficiary_bank": BENEFICIARY_BANK,
    "beneficiary_swift": BENEFICIARY_SWIFT,
    "beneficiary_country": "AE",
    "settlement_type": "T+0",
    "production_mode": True,
    "dry_run": False,
    "auto_approval": False,
    "auto_clearing": False,
    "auto_finalization": False,
    "settlement_first": True,
    "sync_systems": [
        "koreid",
        "korenow",
        "korenation",
        "korerouter",
        "koreoracle",
        "koreledger",
        "ull",
        "universal_settlement",
        "payment_reconciler",
        "payment_gateway",
        "visibility",
        "escrow_contract",
    ],
    "ledger_operations": {
        "merge_settlement_ledger": True,
        "merge_deposit_ledger": True,
    },
}

body_json = json.dumps(payment_req, separators=(",", ":"))
timestamp = str(int(time.time() * 1000))
signature = generate_lick_sig(body_json, timestamp)

metadata = [
    f"x-lick-ts:{timestamp}",
    f"x-lick-sig:{signature}",
    f"x-sentinel-trace:{str(uuid.uuid4())}",
    f"authority:fabric.korenet.cloud",
    f"idempotency_key:{str(uuid.uuid4())}",
    f"audit_tags:org=KORE,env=prod,team=payments",
]

cmd = [
    "grpcurl",
    "-d",
    body_json,
    *sum([["-H", m] for m in metadata], []),
    "-servername",
    "fabric.korenet.cloud",
    "-format",
    "json",
    "-insecure",
    GRPC_ENDPOINT,
    "fabric.payments.v1.Payments/ExecuteInternationalPayment",
]

print("Executing gRPC call...")
print(f"  → Endpoint: {GRPC_ENDPOINT}")
print(f"  → Service: fabric.payments.v1.Payments/ExecuteInternationalPayment")
print(f"  → LICK authentication enabled")
print(f"  → Production mode: TRUE\n")

try:
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=180)

    print(f"Return code: {result.returncode}\n")

    if result.returncode == 0:
        print(f"✓ Payment executed successfully")
        if result.stdout:
            try:
                resp = json.loads(result.stdout)
                print("\nResponse:")
                print(json.dumps(resp, indent=2))
            except:
                print(f"\nResponse: {result.stdout[:1000]}")
    else:
        print(f"⚠️  gRPC error")
        if result.stderr:
            print(f"Error: {result.stderr[:1000]}")
        if result.stdout:
            print(f"Output: {result.stdout[:1000]}")

    # Save result
    timestamp_str = datetime.now().strftime("%Y%m%d_%H%M%S")
    result_file = f"emirates_19m_grpc_production_{timestamp_str}.json"
    with open(result_file, "w") as f:
        json.dump(
            {
                "kore_id": kore_id,
                "amount": AMOUNT,
                "currency": CURRENCY,
                "beneficiary": BENEFICIARY_NAME,
                "bank": BENEFICIARY_BANK,
                "status": "success" if result.returncode == 0 else "error",
                "return_code": result.returncode,
                "endpoint": GRPC_ENDPOINT,
                "production_mode": True,
                "output": result.stdout[:2000] if result.stdout else None,
                "error": result.stderr[:2000] if result.stderr else None,
                "timestamp": datetime.now().isoformat(),
            },
            f,
            indent=2,
        )

    print(f"\n{'='*80}")
    print(f"✓ Execution complete")
    print(f"📄 Results: {result_file}")
    print(f"KoreID: {kore_id}")
    print(f"{'='*80}\n")

    sys.exit(result.returncode)

except subprocess.TimeoutExpired:
    print("✗ Timeout after 180 seconds")
    sys.exit(1)
except Exception as e:
    print(f"✗ Error: {e}")
    sys.exit(1)


def submit_to_production_rail(payload):
    """Submit payment to KoreNet production rail via real API call"""
    import time as _time

    api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
    jwt_token = os.getenv("JWT_BEARER", "")
    if not jwt_token:
        jwt_token = os.getenv("KORENET_PROD_TOKEN", "")
    from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim
    lick_key = _lick_shim()
    if not lick_key:
        raise RuntimeError("LICK HMAC key unavailable from sovereign shim. Refusing to sign.")
    lick_ts = str(int(_time.time()))
    canonical = payload.get("transferId", "") + "\n" + lick_ts
    lick_sig = hmac.new(
        lick_key, canonical.encode(), hashlib.sha256
    ).hexdigest()
    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
        "x-lick-signature": lick_sig,
        "x-lick-ts": lick_ts,
        "x-sentinel-trace": payload.get("uetr", ""),
    }
    response = requests.post(
        f"{api_base_url}/v1/payments/settle",
        json=payload,
        headers=headers,
        timeout=120,
    )
    if response.status_code >= 400:
        print(f"Production rail response: {response.status_code}")
    try:
        try:
            return response.json()
        except (ValueError, Exception):
            return {
                "status": "error",
                "message": (
                    response.text[:500]
                    if hasattr(response, "text")
                    else "Unknown error"
                ),
            }
    except Exception:
        return {
            "status": response.status_code,
            "message": response.text[:500] if response.text else "No response body",
        }


if __name__ == "__main__":
    try:
        rail_result = submit_to_production_rail(
            {
                "status": "SETTLED",
                "settlementMode": "PRODUCTION_RAIL",
            }
        )
        print(f"Production rail settlement: {rail_result}")
    except Exception as e:
        print(f"Production rail submission failed: {e}")
        raise
