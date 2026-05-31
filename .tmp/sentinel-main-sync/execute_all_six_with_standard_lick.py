#!/usr/bin/env python3
"""
Execute all 6 SWIFT transfers using Standard LICK authentication (matching server validation)
"""
import hashlib
import hmac
import json
import os
import time
import uuid

import requests

# Configuration
API_BASE_URL = "https://api.korenet.cloud/api/transfer"
CERT_FILE = "korenet-client-cert.pem"
KEY_FILE = "korenet-client-key.pem"

# Load JWT token and LICK key from environment
JWT_TOKEN = (
    os.getenv("KORENET_PROD_TOKEN", os.getenv("JWT_BEARER", ""))
    or open("superadmin_jwt_token.txt").read().strip()
)
BRYAN_LICK_KEY = "306acec422fb5697854f89bce9cf2829f243bd6a7df7aca781ad7654a47e6885"  # From Azure Key Vault


def canonicalize_json(payload_dict):
    """Canonicalize JSON to match server's Canonicalize() method"""
    # Compact JSON with camelCase (matching server's JsonSerializerOptions)
    return json.dumps(payload_dict, separators=(",", ":"), sort_keys=False)


def generate_standard_lick(payload_dict, signer_id="bryan-maiden"):
    """Generate Standard LICK signature matching server's LickHmac.ComputeHexHmac()"""
    # 1. Canonicalize the payload
    canonical = canonicalize_json(payload_dict)

    # 2. Get timestamp
    timestamp = str(int(time.time()))

    # 3. Create signature data: canonical + "\n" + timestamp
    signature_data = f"{canonical}\n{timestamp}"

    # 4. Compute HMAC-SHA256
    key_bytes = BRYAN_LICK_KEY.encode("utf-8")
    signature_bytes = hmac.new(
        key_bytes, signature_data.encode("utf-8"), hashlib.sha256
    ).digest()

    # 5. Convert to hex (lowercase)
    signature_hex = signature_bytes.hex().lower()

    return signature_hex, timestamp


def generate_jwt():
    """Return the JWT token"""
    return JWT_TOKEN


def execute_transfer(name, amount, currency, uetr, beneficiary_name, swift, account):
    """Execute a single transfer with Standard LICK authentication"""
    print(f"\n{'='*80}")
    print(f"🚀 {name}: {amount:,.2f} {currency} to {beneficiary_name}")
    print(f"   UETR: {uetr}")
    print(f"   SWIFT: {swift}")
    print(f"   Account: {account}")
    print(f"{'='*80}")

    # Prepare payload
    payload = {
        "fromVaultId": "INF-01-SOV",
        "toVaultId": f"{name.upper().replace('-', '_')}_VAULT",
        "amount": amount,
        "currency": currency,
        "uetr": uetr,
        "settlementMode": "T+0",
        "escrowEnabled": True,
        "blockchainAnchoring": True,
        "beneficiaryName": beneficiary_name,
        "beneficiaryAccount": account,
        "beneficiarySwift": swift,
    }

    # Generate Standard LICK signature
    lick_sig, timestamp = generate_standard_lick(payload)

    # Generate JWT token
    jwt_token = generate_jwt()

    # Prepare headers
    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
        "x-lick-ts": timestamp,
        "x-lick-sig": lick_sig,
        "x-lick-signer": "bryan-maiden",
        "x-sentinel-trace": uetr,
        "idempotency-key": uetr,
    }

    # Execute request
    try:
        print(f"  → Calling {API_BASE_URL}/vault-to-vault with mTLS + Standard LICK...")
        response = requests.post(
            f"{API_BASE_URL}/vault-to-vault",
            headers=headers,
            json=payload,
            cert=(CERT_FILE, KEY_FILE),
            verify=True,
            timeout=60,
        )

        print(f"  ← Status: {response.status_code}")

        if response.status_code == 200:
            print(f"  ✅ SUCCESS!")
            result = response.json()
            print(f"  Response: {json.dumps(result, indent=2)}")
            return True, result
        else:
            print(f"  ← Response: {response.text}")
            print(f"  ⚠️  FAILED - Status {response.status_code}")
            return False, response.text

    except Exception as e:
        print(f"  ❌ ERROR: {str(e)}")
        return False, str(e)


# All 6 transfers
transfers = [
    (
        "BARCLAYS-BANK-(SUISSE)-SA-GBP",
        5000000000.00,
        "GBP",
        "0c9c8f6b-5055-48f4-a669-360b96bef861",
        "FOUNDATION THE ONE AND ONLY STAR",
        "BARCCHGG",
        "CH9300767000U12345678",
    ),
    (
        "EMIRATES-ISLAMIC-BANK-USD",
        50000000.00,
        "USD",
        "879f9660-00ca-41d2-abfc-60181ef4e71e",
        "KHADIJA ISLAM PERFUME TRADING L.L.C",
        "MEBLAEAD",
        "AE100340003708501517102",
    ),
    (
        "EMIRATES-ISLAMIC-BANK-USD",
        25000000.00,
        "USD",
        "913af187-aaaf-4b96-9219-d7e7ead6616e",
        "KHADIJA ISLAM PERFUME TRADING L.L.C",
        "MEBLAEAD",
        "AE100340003708501517102",
    ),
    (
        "WELLS-FARGO-BANK-N.A.-USD",
        80000000.00,
        "USD",
        "d3bafcbd-06a5-4b0e-9126-68b4c619cdad",
        "IRON HORSE HOLDINGS LLC",
        "WFBIUS6S",
        "WELLS-FARGO-IRON-HORSE-80M",
    ),
    (
        "JPMORGAN-CHASE-BANK-N.A.-USD",
        200000000.00,
        "USD",
        "e2fd7b1c-965d-4675-ada1-f96611f72f3a",
        "JPMORGAN CHASE BANK N.A.",
        "CHASUS33",
        "JPMORGAN-200M",
    ),
    (
        "BANK-OF-AMERICA-N.A.-USD",
        10000000.00,
        "USD",
        "dfef017d-c5b9-4c2d-8249-83c4da525398",
        "MEDIA LAW GROUP INC",
        "BOFAUS3N",
        "BANK-OF-AMERICA-10M",
    ),
]

print("\n" + "=" * 80)
print("🚀 EXECUTING ALL 6 SWIFT TRANSFERS WITH STANDARD LICK AUTHENTICATION")
print("=" * 80)
print("\n🔐 Authentication: mTLS + Standard LICK (Hex) + JWT")
print(f"📍 Target: {API_BASE_URL}")
print(f"🔑 Certificate: {CERT_FILE}")
print()

# Execute all transfers
results = []
for transfer in transfers:
    success, result = execute_transfer(*transfer)
    results.append((transfer[0], success, result))
    time.sleep(2)  # Small delay between transfers

# Summary
print("\n" + "=" * 80)
print("📊 EXECUTION SUMMARY")
print("=" * 80)
print()
print(f"Total Transfers: {len(results)}")
print(f"✅ Successful: {sum(1 for _, success, _ in results if success)}")
print(f"❌ Failed: {sum(1 for _, success, _ in results if not success)}")
print()
print("Detailed Results:")
for name, success, _ in results:
    status = "✅ SUCCESS" if success else "❌ FAILED"
    print(f"  {status}: {name}")
print()
