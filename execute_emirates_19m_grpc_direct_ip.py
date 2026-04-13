#!/usr/bin/env python3
"""
Execute Emirates 19M USD via gRPC using direct IP address
Bypasses DNS resolution issues by connecting directly to 4.236.240.87:443
"""

import os
import sys
import json
import hmac
import hashlib
import time
import uuid
from datetime import datetime
import subprocess

# Payment Configuration
AMOUNT = 19000000.00
CURRENCY = "USD"
SENDER_VAULT = "1560706447"
BENEFICIARY_NAME = "KHADIJA ISLAM PERFUME TRADING L.L.C"
BENEFICIARY_ACCOUNT = "3708501517102"
BENEFICIARY_IBAN = "AE100340003708501517102"
BENEFICIARY_BANK = "Emirates Islamic Bank (P.J.S.C)"
BENEFICIARY_SWIFT = "MEBLAEADXXX"

# Use direct IP instead of domain
GRPC_ENDPOINT = "4.236.240.87:443"

JWT_SECRET = "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade".encode()

print(f"\n{'='*80}")
print("EMIRATES 19M USD - gRPC DIRECT IP EXECUTION")
print(f"{'='*80}\n")


def generate_kore_id():
    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
    unique_id = str(uuid.uuid4())[:8].upper()
    return f"KORE-TXN-{timestamp}-{unique_id}"


def generate_lick_sig(body_json: str, timestamp: str) -> str:
    canonical = f"{body_json}\n{timestamp}".encode()
    return hmac.new(JWT_SECRET, canonical, hashlib.sha256).hexdigest()


kore_id = generate_kore_id()

print(f"Payment: ${AMOUNT:,.2f} {CURRENCY}")
print(f"KoreID: {kore_id}")
print(f"From: Capitec vault {SENDER_VAULT}")
print(f"To: {BENEFICIARY_NAME}")
print(f"Bank: {BENEFICIARY_BANK}, Dubai")
print(f"IBAN: {BENEFICIARY_IBAN}")
print(f"\nConnection: gRPC to {GRPC_ENDPOINT} (Direct IP)")
print(f"Mode: PRODUCTION\n")

payment_req = {
    "kore_id": kore_id,
    "amount": AMOUNT,
    "currency": CURRENCY,
    "sender_vault": SENDER_VAULT,
    "sender_bank": "Capitec Bank",
    "sender_swift": "CABLZAJJ",
    "beneficiary_name": BENEFICIARY_NAME,
    "beneficiary_account": BENEFICIARY_ACCOUNT,
    "beneficiary_iban": BENEFICIARY_IBAN,
    "beneficiary_bank": BENEFICIARY_BANK,
    "beneficiary_swift": BENEFICIARY_SWIFT,
    "settlement_type": "T+0",
    "production_mode": True,
    "dry_run": False,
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
}

body_json = json.dumps(payment_req, separators=(",", ":"))
timestamp = str(int(time.time() * 1000))
signature = generate_lick_sig(body_json, timestamp)

metadata = [
    f"x-lick-ts:{timestamp}",
    f"x-lick-sig:{signature}",
    f"x-sentinel-trace:{str(uuid.uuid4())}",
    f"authority:fabric.korenet.cloud",  # SNI for TLS
    f"idempotency_key:{str(uuid.uuid4())}",
]

cmd = [
    "grpcurl",
    "-d",
    body_json,
    *sum([["-H", m] for m in metadata], []),
    "-servername",
    "fabric.korenet.cloud",  # SNI for TLS
    "-format",
    "json",
    "-insecure",  # Skip cert verification since using IP
    GRPC_ENDPOINT,
    "fabric.payments.v1.Payments/ExecuteInternationalPayment",
]

print("Executing gRPC call to direct IP...")
try:
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=180)

    print(f"\nReturn code: {result.returncode}")

    if result.returncode == 0:
        print(f"✓ Success")
        if result.stdout:
            try:
                resp = json.loads(result.stdout)
                print(json.dumps(resp, indent=2))
            except:
                print(result.stdout[:1000])
    else:
        print(f"⚠️  Error")
        if result.stderr:
            print(f"Error: {result.stderr[:1000]}")
        if result.stdout:
            print(f"Output: {result.stdout[:1000]}")

    # Save result
    timestamp_str = datetime.now().strftime("%Y%m%d_%H%M%S")
    with open(f"emirates_19m_grpc_ip_{timestamp_str}.json", "w") as f:
        json.dump(
            {
                "kore_id": kore_id,
                "status": "success" if result.returncode == 0 else "error",
                "return_code": result.returncode,
                "output": result.stdout[:2000] if result.stdout else None,
                "error": result.stderr[:2000] if result.stderr else None,
                "timestamp": datetime.now().isoformat(),
            },
            f,
            indent=2,
        )

    print(f"\n✓ Complete - KoreID: {kore_id}")
    sys.exit(result.returncode)

except subprocess.TimeoutExpired:
    print("✗ Timeout")
    sys.exit(1)
except Exception as e:
    print(f"✗ Error: {e}")
    sys.exit(1)
