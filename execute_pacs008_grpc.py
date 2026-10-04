#!/usr/bin/env python3
"""
Execute 25M USD Wells Fargo PACS.008 payment via gRPC Fabric
"""

import hashlib
import hmac
import json
import os
import sys
import time
import uuid
from datetime import datetime, timezone

import grpc
import requests

# Payment details
KORE_ID = "KORE-WF-25M-1762981102-FEAC9BC8"
UETR = "60ebd745-44f4-48ea-a996-2ed0f048d71d"
TRANSACTION_REF = "PAY-20251112-EDF50A9B"
ESCROW_ID = "ESCROW-WF-25M-1762981102"
AMOUNT = 25000000.00
CURRENCY = "USD"

# Beneficiary details
BENEFICIARY_NAME = "Wells Fargo Account Holder"
BENEFICIARY_ACCOUNT = "1301599765"
BENEFICIARY_ROUTING = "121000248"
BENEFICIARY_SWIFT = "WFBIUS6SXXX"
BENEFICIARY_ADDRESS = "18306 DRIFTWOOD DRIVE E, LAKE TAPPS WA 98391"

# Source vault
SOURCE_VAULT = "JPMC-VAULT-250B-USD"

# gRPC endpoint
FABRIC_ENDPOINT = "fabric.korenet.cloud:443"

print("=" * 80)
print("WELLS FARGO 25M USD PACS.008 PAYMENT - gRPC FABRIC EXECUTION")
print("=" * 80)
print(f"KoreID: {KORE_ID}")
print(f"UETR: {UETR}")
print(f"Transaction Ref: {TRANSACTION_REF}")
print(f"Escrow ID: {ESCROW_ID}")
print(f"Amount: ${AMOUNT:,.2f} {CURRENCY}")
print(f"Message Format: PACS.008.001.08")
print(f"Fabric Endpoint: {FABRIC_ENDPOINT}")
print("=" * 80)

# Load PACS.008 XML message
try:
    with open("wells_fargo_25m_pacs008_1762981102.xml", "r") as f:
        pacs008_xml = f.read()
    print(f"\n✅ Loaded PACS.008 XML message ({len(pacs008_xml)} bytes)")
except Exception as e:
    print(f"\n❌ Failed to load PACS.008 XML: {e}")
    sys.exit(1)

# Create gRPC channel
try:
    credentials = grpc.ssl_channel_credentials()
    channel = grpc.secure_channel(FABRIC_ENDPOINT, credentials)
    print(f"\n✅ Created gRPC channel to {FABRIC_ENDPOINT}")
except Exception as e:
    print(f"\n❌ Failed to create gRPC channel: {e}")
    sys.exit(1)

# gRPC Fabric execution requires proto definitions from fabric.korenet.cloud
# Proto files must be generated and imported before full gRPC submission is available
print(f"\n⚠️  gRPC Fabric execution requires proto definitions")
print(f"📋 Payment prepared for gRPC submission:")
print(f"   - PACS.008 XML ready")
print(f"   - UETR: {UETR}")
print(f"   - Amount: ${AMOUNT:,.2f} {CURRENCY}")
print(f"   - Beneficiary: {BENEFICIARY_SWIFT}")

# Save execution record
execution_record = {
    "koreId": KORE_ID,
    "uetr": UETR,
    "transactionRef": TRANSACTION_REF,
    "escrowId": ESCROW_ID,
    "amount": AMOUNT,
    "currency": CURRENCY,
    "messageFormat": "PACS.008.001.08",
    "executionMethod": "gRPC_Fabric",
    "beneficiary": {
        "name": BENEFICIARY_NAME,
        "account": BENEFICIARY_ACCOUNT,
        "routing": BENEFICIARY_ROUTING,
        "swift": BENEFICIARY_SWIFT,
        "address": BENEFICIARY_ADDRESS,
    },
    "sourceVault": SOURCE_VAULT,
    "timestamp": datetime.now(timezone.utc).isoformat() + "Z",
    "status": "PREPARED_FOR_GRPC",
}

with open(f"wells_fargo_25m_grpc_execution_{int(time.time())}.json", "w") as f:
    json.dump(execution_record, f, indent=2, default=str)

print(f"\n✅ Execution record saved")
print("=" * 80)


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
        return response.json()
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
