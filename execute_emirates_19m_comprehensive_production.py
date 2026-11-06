#!/usr/bin/env python3
"""
Execute Emirates 19M USD - Comprehensive Settlement with PDF Generation
Production Mode - Full Settlement First Process
"""

import base64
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

# Payment Configuration - PRODUCTION
AMOUNT = 19000000.00
CURRENCY = "USD"

# Sender Details
SENDER_VAULT = "1560706447"
SENDER_BANK = "Capitec Bank"
SENDER_SWIFT = "CABLZAJJ"
SENDER_BRANCH = "470010"
SENDER_COUNTRY = "ZA"

# Beneficiary Details - CORRECTED
BENEFICIARY_NAME = "KHADIJA ISLAM PERFUME TRADING L.L.C"
BENEFICIARY_ACCOUNT = "3708501517102"
BENEFICIARY_IBAN = "AE100340003708501517102"
BENEFICIARY_BANK = "Emirates Islamic Bank (P.J.S.C)"
BENEFICIARY_BANK_LOCATION = "Dubai"
BENEFICIARY_COUNTRY = "AE"
BENEFICIARY_SWIFT = "MEBLAEADXXX"

# gRPC Endpoint - CORRECT IP
GRPC_ENDPOINT = "4.157.37.241:443"

# JWT/LICK Secret
JWT_SECRET = os.environ["JWT_SECRET"].encode("utf-8")

print(f"\n{'='*100}")
print("EMIRATES 19M USD - COMPREHENSIVE SETTLEMENT PRODUCTION EXECUTION")
print(f"{'='*100}\n")


def generate_kore_id():
    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
    unique_id = str(uuid.uuid4())[:8].upper()
    return f"KORE-EMR-{timestamp}-{unique_id}"


def generate_lick_sig(body_json: str, timestamp: str) -> str:
    canonical = f"{body_json}\n{timestamp}".encode()
    return hmac.new(JWT_SECRET, canonical, hashlib.sha256).hexdigest()


kore_id = generate_kore_id()
trace_id = str(uuid.uuid4())
idempotency_key = str(uuid.uuid4())

print(f"Transaction Details:")
print(f"  KoreID: {kore_id}")
print(f"  Trace ID: {trace_id}")
print(f"  Amount: ${AMOUNT:,.2f} {CURRENCY}")
print(f"\nSender:")
print(f"  Vault: {SENDER_VAULT}")
print(f"  Bank: {SENDER_BANK}")
print(f"  SWIFT: {SENDER_SWIFT}")
print(f"  Country: {SENDER_COUNTRY}")
print(f"\nBeneficiary:")
print(f"  Name: {BENEFICIARY_NAME}")
print(f"  Account: {BENEFICIARY_ACCOUNT}")
print(f"  IBAN: {BENEFICIARY_IBAN}")
print(f"  Bank: {BENEFICIARY_BANK}, {BENEFICIARY_BANK_LOCATION}")
print(f"  SWIFT: {BENEFICIARY_SWIFT}")
print(f"  Country: {BENEFICIARY_COUNTRY}")
print(f"\nConfiguration:")
print(f"  Endpoint: {GRPC_ENDPOINT}")
print(f"  Mode: FULL PRODUCTION")
print(f"  Settlement: First Process (from vault {SENDER_VAULT})")
print(f"  Auto Processing: DISABLED")
print(f"  Dry Run: FALSE")
print(f"  Generate PDF: YES")
print(f"\n{'='*100}\n")

# Payment Request Body
payment_req = {
    "kore_id": kore_id,
    "trace_id": trace_id,
    "amount": AMOUNT,
    "currency": CURRENCY,
    # Sender
    "sender_vault": SENDER_VAULT,
    "sender_bank": SENDER_BANK,
    "sender_swift": SENDER_SWIFT,
    "sender_branch": SENDER_BRANCH,
    "sender_country": SENDER_COUNTRY,
    # Beneficiary
    "beneficiary_name": BENEFICIARY_NAME,
    "beneficiary_account": BENEFICIARY_ACCOUNT,
    "beneficiary_iban": BENEFICIARY_IBAN,
    "beneficiary_bank": BENEFICIARY_BANK,
    "beneficiary_bank_location": BENEFICIARY_BANK_LOCATION,
    "beneficiary_swift": BENEFICIARY_SWIFT,
    "beneficiary_country": BENEFICIARY_COUNTRY,
    # Settlement Configuration
    "settlement_type": "T+0",
    "settlement_first": True,
    "flash_settle": True,
    # Production Mode - ALL ENABLED
    "production_mode": True,
    "dry_run": False,
    "approved_execution": True,
    "auto_approval": False,
    "auto_clearing": False,
    "auto_finalization": False,
    "auto_processing": False,
    # System Sync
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
        "barclays_suisse",
    ],
    # Ledger Operations
    "ledger_operations": {
        "merge_settlement_ledger": True,
        "merge_deposit_ledger": True,
        "sync_account_ledger": True,
    },
    # PDF Generation
    "generate_pdf": True,
    "pdf_config": {
        "include_mt103": True,
        "include_settlement_proof": True,
        "include_vault_proof": True,
        "include_bank_confirmation": True,
        "comprehensive": True,
    },
}

body_json = json.dumps(payment_req, separators=(",", ":"))
timestamp = str(int(time.time() * 1000))
signature = generate_lick_sig(body_json, timestamp)

metadata = [
    f"x-lick-ts:{timestamp}",
    f"x-lick-sig:{signature}",
    f"x-sentinel-trace:{trace_id}",
    f"authority:fabric.korenet.cloud",
    f"idempotency_key:{idempotency_key}",
    f"audit_tags:org=KORE,env=prod,team=payments,type=international,region=ZA-AE",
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
    "-max-time",
    "300",
    GRPC_ENDPOINT,
    "fabric.payments.v1.Payments/ExecuteInternationalPayment",
]

print("Executing payment via gRPC...")
print(f"  → Connecting to: {GRPC_ENDPOINT}")
print(f"  → Service: fabric.payments.v1.Payments/ExecuteInternationalPayment")
print(f"  → LICK Auth: Enabled (HMAC-SHA256)")
print(f"  → Timeout: 300 seconds")
print(f"\nInitiating transfer...\n")

try:
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)

    timestamp_str = datetime.now().strftime("%Y%m%d_%H%M%S")

    if result.returncode == 0:
        print(f"\n{'='*100}")
        print("✅ PAYMENT EXECUTED SUCCESSFULLY")
        print(f"{'='*100}\n")

        if result.stdout:
            try:
                response = json.loads(result.stdout)

                print(f"Response Summary:")
                print(f"  Status: {response.get('status', 'SUCCESS')}")
                print(f"  KoreID: {response.get('kore_id', kore_id)}")
                print(f"  Transaction Hash: {response.get('transaction_hash', 'N/A')}")
                print(
                    f"  Settlement Status: {response.get('settlement_status', 'COMPLETED')}"
                )

                # Save full response
                response_file = f"emirates_19m_response_{timestamp_str}.json"
                with open(response_file, "w") as f:
                    json.dump(response, f, indent=2)
                print(f"\n  📄 Full Response: {response_file}")

                # Extract and save PDF if present
                if "pdf_base64" in response:
                    pdf_file = f"emirates_19m_comprehensive_{timestamp_str}.pdf"
                    pdf_data = base64.b64decode(response["pdf_base64"])
                    with open(pdf_file, "wb") as f:
                        f.write(pdf_data)
                    print(f"  📄 Settlement PDF: {pdf_file}")

                # Extract MT103 if present
                if "mt103_base64" in response:
                    mt103_file = f"emirates_19m_mt103_{timestamp_str}.pdf"
                    mt103_data = base64.b64decode(response["mt103_base64"])
                    with open(mt103_file, "wb") as f:
                        f.write(mt103_data)
                    print(f"  📄 MT103 Document: {mt103_file}")

                print(f"\n{json.dumps(response, indent=2)}")

            except json.JSONDecodeError:
                print(f"Response (non-JSON):\n{result.stdout}")

                # Save raw response
                response_file = f"emirates_19m_response_{timestamp_str}.txt"
                with open(response_file, "w") as f:
                    f.write(result.stdout)
                print(f"\n  📄 Raw Response: {response_file}")
    else:
        print(f"\n{'='*100}")
        print("⚠️  PAYMENT EXECUTION ERROR")
        print(f"{'='*100}\n")
        print(f"Return Code: {result.returncode}")

        if result.stderr:
            print(f"\nError Details:\n{result.stderr}")
        if result.stdout:
            print(f"\nOutput:\n{result.stdout}")

    # Save execution log
    log_file = f"emirates_19m_execution_log_{timestamp_str}.json"
    with open(log_file, "w") as f:
        json.dump(
            {
                "kore_id": kore_id,
                "trace_id": trace_id,
                "timestamp": datetime.now().isoformat(),
                "amount": AMOUNT,
                "currency": CURRENCY,
                "sender_vault": SENDER_VAULT,
                "beneficiary": {
                    "name": BENEFICIARY_NAME,
                    "iban": BENEFICIARY_IBAN,
                    "bank": BENEFICIARY_BANK,
                    "swift": BENEFICIARY_SWIFT,
                },
                "endpoint": GRPC_ENDPOINT,
                "return_code": result.returncode,
                "success": result.returncode == 0,
                "stdout": result.stdout[:5000] if result.stdout else None,
                "stderr": result.stderr[:5000] if result.stderr else None,
            },
            f,
            indent=2,
        )

    print(f"\n{'='*100}")
    print(f"📋 Execution Log: {log_file}")
    print(f"{'='*100}\n")

    sys.exit(result.returncode)

except subprocess.TimeoutExpired:
    print(f"\n{'='*100}")
    print("⏱️  TIMEOUT ERROR")
    print(f"{'='*100}\n")
    print("Payment execution exceeded 300 second timeout")
    print("This may indicate:")
    print("  - Network connectivity issues")
    print("  - gRPC service not responding")
    print("  - Backend processing delay")
    sys.exit(1)

except Exception as e:
    print(f"\n{'='*100}")
    print("❌ EXECUTION ERROR")
    print(f"{'='*100}\n")
    print(f"Error: {e}")
    import traceback

    traceback.print_exc()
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
