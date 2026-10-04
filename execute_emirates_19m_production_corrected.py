#!/usr/bin/env python3
"""
Execute Emirates 19M USD Payment - CORRECTED PRODUCTION VERSION
From: Capitec vault 1560706447
To: KHADIJA ISLAM PERFUME TRADING L.L.C - Emirates Islamic Bank
Full production mode with settlement-first process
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

AMOUNT = 19000000.00
CURRENCY = "USD"

SENDER_VAULT = "1560706447"
SENDER_BANK = "Capitec Bank"
SENDER_SWIFT = "CABLZAJJ"
SENDER_BRANCH = "470010"

BENEFICIARY_NAME = "KHADIJA ISLAM PERFUME TRADING L.L.C"
BENEFICIARY_ACCOUNT = "3708501517102"
BENEFICIARY_IBAN = "AE100340003708501517102"
BENEFICIARY_BANK = "Emirates Islamic Bank (P.J.S.C)"  # CORRECTED
BENEFICIARY_BANK_LOCATION = "Dubai"
BENEFICIARY_SWIFT = "MEBLAEADXXX"  # Emirates Islamic Bank SWIFT

JWT_SECRET_STR = "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade"
JWT_SECRET = JWT_SECRET_STR.encode()

print(f"\n{'='*80}")
print("EMIRATES 19M USD PAYMENT - PRODUCTION EXECUTION (CORRECTED)")
print(f"{'='*80}\n")


def generate_kore_id():
    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
    unique_id = str(uuid.uuid4())[:8].upper()
    return f"KORE-TXN-{timestamp}-{unique_id}"


def generate_lick_signature(body_json: str, timestamp: str) -> str:
    """Generate LICK HMAC-SHA256 signature"""
    canonical = f"{body_json}\n{timestamp}".encode()
    return hmac.new(JWT_SECRET, canonical, hashlib.sha256).hexdigest()


def execute_emirates_payment():
    """Execute Emirates payment via gRPC Fabric"""
    kore_id = generate_kore_id()

    print(f"Payment Details:")
    print(f"  Amount: ${AMOUNT:,.2f} {CURRENCY}")
    print(f"  KoreID: {kore_id}")
    print(f"\nFrom:")
    print(f"  Vault: {SENDER_VAULT}")
    print(f"  Bank: {SENDER_BANK}")
    print(f"  SWIFT: {SENDER_SWIFT}")
    print(f"\nTo:")
    print(f"  Beneficiary: {BENEFICIARY_NAME}")
    print(f"  Account: {BENEFICIARY_ACCOUNT}")
    print(f"  IBAN: {BENEFICIARY_IBAN}")
    print(f"  Bank: {BENEFICIARY_BANK}, {BENEFICIARY_BANK_LOCATION}")
    print(f"  SWIFT: {BENEFICIARY_SWIFT}")
    print(f"\nMode: FULL PRODUCTION (No Mock/Simulation)")
    print(f"Settlement: T+0 (Same-day)")
    print(f"{'='*80}\n")

    payment_request = {
        "kore_id": kore_id,
        "amount": AMOUNT,
        "currency": CURRENCY,
        "sender_vault": SENDER_VAULT,
        "sender_bank": SENDER_BANK,
        "sender_swift": SENDER_SWIFT,
        "sender_branch": SENDER_BRANCH,
        "sender_country": "ZA",
        "beneficiary_name": BENEFICIARY_NAME,
        "beneficiary_account": BENEFICIARY_ACCOUNT,
        "beneficiary_iban": BENEFICIARY_IBAN,
        "beneficiary_bank": BENEFICIARY_BANK,
        "beneficiary_bank_location": BENEFICIARY_BANK_LOCATION,
        "beneficiary_swift": BENEFICIARY_SWIFT,
        "beneficiary_country": "AE",
        "reference": f"Emirates payment {kore_id}",
        "settlement_type": "T+0",
        "payment_purpose": "Trade settlement",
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
            "settlement_first": True,
        },
        "production_mode": True,
        "flash_settle": True,
        "approved_execution": True,
        "dry_run": False,
        "auto_approval": False,
        "auto_clearing": False,
        "auto_finalization": False,
    }

    body_json = json.dumps(payment_request, separators=(",", ":"))
    timestamp = str(int(time.time() * 1000))
    signature = generate_lick_signature(body_json, timestamp)

    grpc_endpoint = "fabric.korenet.cloud:443"
    service = "fabric.payments.v1.Payments"
    method = "ExecuteInternationalPayment"

    metadata = [
        f"x-lick-ts:{timestamp}",
        f"x-lick-sig:{signature}",
        f"x-sentinel-trace:{str(uuid.uuid4())}",
        f"x-krpt-route:direct",
        f"idempotency_key:{str(uuid.uuid4())}",
        f"audit_tags:org=KORE,env=prod,team=payments",
    ]

    print("Executing via gRPC Fabric...")
    print(f"  → Endpoint: {grpc_endpoint}")
    print(f"  → Service: {service}/{method}")
    print(f"  → Production Mode: TRUE")
    print(f"  → LICK authentication enabled")
    print(f"  → Settlement-first process enabled")

    metadata_args = []
    for m in metadata:
        metadata_args.extend(["-H", m])

    cmd = [
        "grpcurl",
        "-d",
        body_json,
        *metadata_args,
        "-format",
        "json",
        grpc_endpoint,
        f"{service}/{method}",
    ]

    try:
        print(f"\n  Executing gRPC call...")
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=180)

        print(f"\n  Return code: {result.returncode}")

        if result.returncode == 0:
            print(f"  ✓ Payment executed successfully")
            if result.stdout:
                try:
                    response = json.loads(result.stdout)
                    print(f"\n  Response:")
                    print(json.dumps(response, indent=2))
                except:
                    print(f"  Response: {result.stdout[:1000]}")
        else:
            print(f"  ⚠️  gRPC error")
            if result.stderr:
                print(f"  Error: {result.stderr[:1000]}")
            if result.stdout:
                print(f"  Output: {result.stdout[:1000]}")

        return {
            "kore_id": kore_id,
            "amount": AMOUNT,
            "currency": CURRENCY,
            "beneficiary": BENEFICIARY_NAME,
            "bank": BENEFICIARY_BANK,
            "status": "success" if result.returncode == 0 else "error",
            "return_code": result.returncode,
            "output": result.stdout[:2000] if result.stdout else None,
            "error": result.stderr[:2000] if result.stderr else None,
            "timestamp": datetime.now().isoformat(),
            "mode": "PRODUCTION",
            "settlement": "T+0",
        }

    except subprocess.TimeoutExpired:
        print(f"  ✗ Timeout after 180 seconds")
        return {"kore_id": kore_id, "status": "timeout", "error": "gRPC call timeout"}
    except Exception as e:
        print(f"  ✗ Error: {str(e)}")
        return {"kore_id": kore_id, "status": "error", "error": str(e)}


print("\n🔹 EXECUTING EMIRATES 19M USD PAYMENT")
result = execute_emirates_payment()

timestamp_str = datetime.now().strftime("%Y%m%d_%H%M%S")
results_file = f"emirates_19m_production_corrected_{timestamp_str}.json"

results = {
    "execution_method": "gRPC Fabric Production",
    "execution_timestamp": datetime.now().isoformat(),
    "payment_details": {
        "amount": AMOUNT,
        "currency": CURRENCY,
        "sender": {"vault": SENDER_VAULT, "bank": SENDER_BANK, "swift": SENDER_SWIFT},
        "beneficiary": {
            "name": BENEFICIARY_NAME,
            "account": BENEFICIARY_ACCOUNT,
            "iban": BENEFICIARY_IBAN,
            "bank": BENEFICIARY_BANK,
            "location": BENEFICIARY_BANK_LOCATION,
            "swift": BENEFICIARY_SWIFT,
        },
    },
    "execution_result": result,
    "production_mode": True,
    "settlement_type": "T+0",
    "corrections_applied": [
        "Bank name corrected to Emirates Islamic Bank (P.J.S.C)",
        "Disabled auto-processing (auto_approval, auto_clearing, auto_finalization set to False)",
        "Enabled production mode",
        "Enabled settlement-first process",
    ],
}

with open(results_file, "w") as f:
    json.dump(results, f, indent=2)

print(f"\n{'='*80}")
print(f"✅ EMIRATES PAYMENT EXECUTION COMPLETE")
print(f"📄 Results: {results_file}")
print(f"{'='*80}\n")

print("Summary:")
print(f"  Amount: ${AMOUNT:,.2f} {CURRENCY}")
print(f"  Status: {result.get('status', 'unknown').upper()}")
print(f"  KoreID: {result.get('kore_id', 'N/A')}")
print(f"  Beneficiary: {BENEFICIARY_NAME}")
print(f"  Bank: {BENEFICIARY_BANK}, {BENEFICIARY_BANK_LOCATION}")
print(f"  Mode: FULL PRODUCTION")
print(f"  Settlement: T+0")
print()

sys.exit(0 if result.get("status") == "success" else 1)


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
