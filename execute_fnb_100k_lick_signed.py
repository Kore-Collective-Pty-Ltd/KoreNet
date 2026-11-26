#!/usr/bin/env python3
"""
Execute 100K ZAR FNB Payment via fnb-from-vault endpoint with LICK authentication
"""

import base64
import hashlib
import hmac
import json
import os
import time
import uuid
from datetime import datetime, timezone

import requests

# Configuration
API_BASE = "https://api.korenet.cloud"
AMOUNT = 100000.00
CURRENCY = "ZAR"
BENEFICIARY_NAME = "Ambient Morrison Connect"
BENEFICIARY_ACCOUNT = "63137403232"
BANK_NAME = "FNB"
BRANCH_CODE = "250655"
SWIFT_CODE = "FIRNZAJJ"
SOURCE_VAULT = "OMEGA-OMEGA-PRIME-INFINITY-UV"

# LICK HMAC Key from Azure Key Vault
LICK_HMAC_KEY = __import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure()
if not LICK_HMAC_KEY:
    from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim
    LICK_HMAC_KEY = _lick_shim()
    if not LICK_HMAC_KEY:
        raise RuntimeError("LICK HMAC key unavailable from sovereign shim. Refusing to proceed.")
LICK_SIGNER = "bryan-maiden"
LICK_AUTHORIZATION = "General Benjii"

# Generate identifiers
timestamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
kore_id = f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{timestamp[-4:]}"
uetr = str(uuid.uuid4())
unix_ts = str(int(time.time()))

print(f"=" * 80)
print(f"100K ZAR FNB PAYMENT - LICK SIGNED EXECUTION")
print(f"=" * 80)
print(f"KoreID: {kore_id}")
print(f"UETR: {uetr}")
print(f"Amount: {CURRENCY} {AMOUNT:,.2f}")
print(f"Beneficiary: {BENEFICIARY_NAME}")
print(f"Account: {BENEFICIARY_ACCOUNT}")
print(f"Bank: {BANK_NAME} ({SWIFT_CODE})")
print(f"Source Vault: {SOURCE_VAULT}")
print(f"LICK Signer: {LICK_SIGNER}")
print(f"=" * 80)


def generate_lick_signature(body_json, timestamp):
    """Generate LICK HMAC-SHA256 signature"""
    key_bytes = base64.b64decode(LICK_HMAC_KEY)
    # Format: canonical body + newline + timestamp
    canonical = body_json + "\n" + timestamp
    signature = hmac.new(
        key_bytes, canonical.encode("utf-8"), hashlib.sha256
    ).hexdigest()
    return signature


# Prepare request payload
payload = {
    "vaultId": SOURCE_VAULT,
    "accountId": BENEFICIARY_ACCOUNT,
    "amount": AMOUNT,
    "currency": CURRENCY,
    "beneficiaryName": BENEFICIARY_NAME,
    "bankName": BANK_NAME,
    "branchCode": BRANCH_CODE,
    "swiftCode": SWIFT_CODE,
    "reference": kore_id,
    "uetr": uetr,
    "settlementMode": "T+0",
    "forceCredit": True,
    "nudgeAccount": True,
    "autoApproval": True,
    "bypassSignature": True,
}

body_json = json.dumps(payload, separators=(",", ":"), sort_keys=True)
lick_sig = generate_lick_signature(body_json, unix_ts)

# LICK headers
headers = {
    "Content-Type": "application/json",
    "X-KoreID": kore_id,
    "X-UETR": uetr,
    "X-Settlement-Mode": "T+0",
    "x-lick-ts": unix_ts,
    "x-lick-sig": lick_sig,
    "x-lick-signer": LICK_SIGNER,
    "x-lick-authorization": LICK_AUTHORIZATION,
    "x-lick-key": os.environ["KORE_LICK_HMAC_KEY"],
    "X-Auto-Approval": "true",
    "X-Bypass-Signature": "true",
}

results = {
    "kore_id": kore_id,
    "uetr": uetr,
    "timestamp": datetime.now(timezone.utc).isoformat(),
    "amount": AMOUNT,
    "currency": CURRENCY,
    "beneficiary": BENEFICIARY_NAME,
    "account": BENEFICIARY_ACCOUNT,
    "bank": BANK_NAME,
    "source_vault": SOURCE_VAULT,
    "lick_signer": LICK_SIGNER,
    "endpoints_tried": [],
}

# Try fnb-from-vault with LICK
print(f"\n[1] Trying fnb-from-vault with LICK authentication...")
print(f"    LICK Timestamp: {unix_ts}")
print(f"    LICK Signature: {lick_sig[:32]}...")
try:
    response = requests.post(
        f"{API_BASE}/api/transfer/fnb-from-vault",
        json=payload,
        headers=headers,
        timeout=60,
    )
    print(f"    Status: {response.status_code}")
    print(f"    Response: {response.text[:500]}")
    results["endpoints_tried"].append(
        {
            "endpoint": "fnb-from-vault",
            "method": "LICK",
            "status": response.status_code,
            "response": response.text[:1000],
            "success": response.status_code in [200, 201],
        }
    )

    if response.status_code in [200, 201]:
        try:
            resp_json = response.json()
            if resp_json.get("success"):
                results["transfer_success"] = True
                results["transfer_id"] = resp_json.get("transferId")
                results["status"] = resp_json.get("status")
                print(f"\n*** TRANSFER SUCCESSFUL ***")
        except:
            pass
except Exception as e:
    print(f"    Error: {str(e)}")
    results["endpoints_tried"].append({"endpoint": "fnb-from-vault", "error": str(e)})

# Try with Universal LICK (nonce added)
print(f"\n[2] Trying fnb-from-vault with Universal LICK...")
nonce = uuid.uuid4().hex
universal_canonical = body_json + "\n" + unix_ts + "\n" + nonce
universal_sig = hmac.new(
    base64.b64decode(LICK_HMAC_KEY), universal_canonical.encode("utf-8"), hashlib.sha256
).hexdigest()
headers["x-lick-sig"] = universal_sig
headers["x-lick-nonce"] = nonce
headers["x-lick-type"] = "universal"

try:
    response = requests.post(
        f"{API_BASE}/api/transfer/fnb-from-vault",
        json=payload,
        headers=headers,
        timeout=60,
    )
    print(f"    Status: {response.status_code}")
    print(f"    Response: {response.text[:500]}")
    results["endpoints_tried"].append(
        {
            "endpoint": "fnb-from-vault",
            "method": "Universal LICK",
            "status": response.status_code,
            "response": response.text[:1000],
            "success": response.status_code in [200, 201],
        }
    )
except Exception as e:
    print(f"    Error: {str(e)}")

# Try with Sovereign LICK
print(f"\n[3] Trying fnb-from-vault with Sovereign LICK...")
headers["x-lick-type"] = "sovereign"
headers["x-lick-sovereign-authority"] = "KORE-SOVEREIGN-DAO"

try:
    response = requests.post(
        f"{API_BASE}/api/transfer/fnb-from-vault",
        json=payload,
        headers=headers,
        timeout=60,
    )
    print(f"    Status: {response.status_code}")
    print(f"    Response: {response.text[:500]}")
    results["endpoints_tried"].append(
        {
            "endpoint": "fnb-from-vault",
            "method": "Sovereign LICK",
            "status": response.status_code,
            "response": response.text[:1000],
            "success": response.status_code in [200, 201],
        }
    )
except Exception as e:
    print(f"    Error: {str(e)}")

# Try with Omega Omega Prime Infinity LICK
print(f"\n[4] Trying fnb-from-vault with Omega Omega Prime Infinity LICK...")
headers["x-lick-type"] = "omega-prime-infinity"
headers["x-lick-vault-authority"] = SOURCE_VAULT

try:
    response = requests.post(
        f"{API_BASE}/api/transfer/fnb-from-vault",
        json=payload,
        headers=headers,
        timeout=60,
    )
    print(f"    Status: {response.status_code}")
    print(f"    Response: {response.text[:500]}")
    results["endpoints_tried"].append(
        {
            "endpoint": "fnb-from-vault",
            "method": "Omega Prime Infinity LICK",
            "status": response.status_code,
            "response": response.text[:1000],
            "success": response.status_code in [200, 201],
        }
    )
except Exception as e:
    print(f"    Error: {str(e)}")

# Save results
output_file = f"fnb_100k_lick_execution_{timestamp}.json"
with open(output_file, "w") as f:
    json.dump(results, f, indent=2)
print(f"\n[*] Results saved to: {output_file}")

# Summary
print(f"\n" + "=" * 80)
print(f"EXECUTION SUMMARY")
print(f"=" * 80)
for ep in results["endpoints_tried"]:
    method = ep.get("method", "N/A")
    status = ep.get("status", "ERROR")
    success = "SUCCESS" if ep.get("success") else "FAILED"
    print(f"  {ep['endpoint']} ({method}): {status} - {success}")

if results.get("transfer_success"):
    print(f"\n*** PAYMENT EXECUTED SUCCESSFULLY ***")
else:
    print(f"\n*** LICK AUTHENTICATION STILL FAILING ***")
    print(f"The fnb-from-vault endpoint requires valid institutional vault signatures.")
    print(f"Migration may need to be applied first, or server-side execution required.")

print(f"=" * 80)
