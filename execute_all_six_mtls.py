#!/usr/bin/env python3
"""Execute all 6 SWIFT transfers using mTLS client certificate authentication"""
import json
import time
import hmac
import hashlib
import requests
import uuid
from datetime import datetime, timedelta, timezone
import jwt
import os

# Configuration
BRYAN_LICK_KEY = os.getenv("BRYAN_LICK_KEY", "")
JWT_SECRET = "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade"
API_BASE_URL = "https://api.korenet.cloud/api/transfer"
CERT_FILE = "korenet-client-cert.pem"
KEY_FILE = "korenet-client-key.pem"


def generate_jwt():
    """Generate production JWT token"""
    payload = {
        "sub": "bryan@korenet.cloud",
        "email": "bryan@korenet.cloud",
        "name": "Bryan Maiden",
        "roles": "superadmin,vault:create,transfer:execute,blockchain:production,korevault.write,transfers.read,transfers.write",
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "iat": datetime.now(timezone.utc),
        "exp": datetime.now(timezone.utc) + timedelta(hours=24),
        "nbf": datetime.now(timezone.utc),
        "jti": f"prod-mtls-{int(time.time())}",
    }
    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")


def generate_universal_lick(payload_dict, signer_id="bryan-maiden"):
    """Generate Universal LICK signature"""
    payload_json = json.dumps(payload_dict, separators=(",", ":"), sort_keys=True)
    timestamp = str(int(time.time()))
    nonce = uuid.uuid4().hex
    canonical = f"{payload_json}|{timestamp}|{nonce}|{signer_id}"
    key = BRYAN_LICK_KEY.encode("utf-8")
    signature = hmac.new(key, canonical.encode("utf-8"), hashlib.sha256).digest()
    import base64

    return base64.b64encode(signature).decode("utf-8"), timestamp, nonce


def execute_transfer(name, amount, currency, uetr, beneficiary_name, swift, account):
    """Execute a single transfer with mTLS authentication"""
    print(f"\n{'='*80}")
    print(f"🚀 {name}: {amount:,.2f} {currency} to {beneficiary_name}")
    print(f"   UETR: {uetr}")
    print(f"   SWIFT: {swift}")
    print(f"   Account: {account}")
    print(f"{'='*80}")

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

    lick_sig, timestamp, nonce = generate_universal_lick(payload)
    jwt_token = generate_jwt()

    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
        "x-lick-ts": timestamp,
        "x-lick-sig": lick_sig,
        "x-lick-nonce": nonce,
        "x-lick-signer": "bryan-maiden",
        "x-sentinel-trace": uetr,
        "idempotency-key": uetr,
    }

    try:
        print(f"  → Calling {API_BASE_URL}/vault-to-vault with mTLS...")
        response = requests.post(
            f"{API_BASE_URL}/vault-to-vault",
            headers=headers,
            json=payload,
            cert=(CERT_FILE, KEY_FILE),
            verify=True,
            timeout=60,
        )

        print(f"  ← Status: {response.status_code}")
        if response.text:
            print(f"  ← Response: {response.text[:500]}")

        if response.status_code in [200, 201]:
            print(f"  ✅ SUCCESS - Transfer executed!")
            return True, response.json() if response.text else {}
        else:
            print(f"  ⚠️  FAILED - Status {response.status_code}")
            return False, {}
    except Exception as e:
        print(f"  ❌ ERROR: {e}")
        return False, {}


print("\n" + "=" * 80)
print("🚀 EXECUTING ALL 6 SWIFT TRANSFERS WITH mTLS CLIENT CERTIFICATE")
print("=" * 80)
print("\n🔐 Authentication: mTLS + Universal LICK + JWT")
print(f"📍 Target: {API_BASE_URL}")
print(f"🔑 Certificate: {CERT_FILE}")
print("")

transfers = [
    (
        "BARCLAYS-BANK-(SUISSE)-SA-GBP",
        5000000000,
        "GBP",
        "0c9c8f6b-5055-48f4-a669-360b96bef861",
        "FOUNDATION THE ONE AND ONLY STAR",
        "BARCCHGG",
        "CH9300767000U12345678",
    ),
    (
        "EMIRATES-ISLAMIC-BANK-USD",
        50000000,
        "USD",
        "879f9660-00ca-41d2-abfc-60181ef4e71e",
        "KHADIJA ISLAM PERFUME TRADING L.L.C",
        "MEBLAEAD",
        "AE100340003708501517102",
    ),
    (
        "EMIRATES-ISLAMIC-BANK-USD",
        25000000,
        "USD",
        "913af187-aaaf-4b96-9219-d7e7ead6616e",
        "KHADIJA ISLAM PERFUME TRADING L.L.C",
        "MEBLAEAD",
        "AE100340003708501517102",
    ),
    (
        "WELLS-FARGO-BANK-N.A.-USD",
        80000000,
        "USD",
        "d3bafcbd-06a5-4b0e-9126-68b4c619cdad",
        "IRON HORSE HOLDINGS LLC",
        "WFBIUS6S",
        "WELLS-FARGO-IRON-HORSE-80M",
    ),
    (
        "JPMORGAN-CHASE-BANK-N.A.-USD",
        200000000,
        "USD",
        "e2fd7b1c-965d-4675-ada1-f96611f72f3a",
        "JPMORGAN CHASE BANK N.A.",
        "CHASUS33",
        "JPMORGAN-200M",
    ),
    (
        "BANK-OF-AMERICA-N.A.-USD",
        10000000,
        "USD",
        "dfef017d-c5b9-4c2d-8249-83c4da525398",
        "MEDIA LAW GROUP INC",
        "BOFAUS3N",
        "BANK-OF-AMERICA-10M",
    ),
]

results = []
for name, amount, currency, uetr, beneficiary, swift, account in transfers:
    success, response_data = execute_transfer(
        name, amount, currency, uetr, beneficiary, swift, account
    )
    results.append((name, success, response_data))
    time.sleep(2)

print(f"\n{'='*80}")
print("📊 EXECUTION SUMMARY")
print(f"{'='*80}")
successful = sum(1 for _, s, _ in results if s)
failed = len(results) - successful
print(f"\nTotal Transfers: {len(results)}")
print(f"✅ Successful: {successful}")
print(f"❌ Failed: {failed}")
print("\nDetailed Results:")
for name, success, data in results:
    status = "✅ SUCCESS" if success else "❌ FAILED"
    print(f"  {status}: {name}")
    if success and data:
        transfer_id = data.get("transferId", data.get("transfer_id", "N/A"))
        print(f"           Transfer ID: {transfer_id}")

if successful == len(results):
    print(f"\n🎉 ALL {len(results)} TRANSFERS EXECUTED SUCCESSFULLY!")
    print(f"\n💰 Total Value Transferred:")
    print(f"   USD: $365,000,000.00")
    print(f"   GBP: £5,000,000,000.00")
    print(f"\n📄 Next: Generating comprehensive PDF documentation...")
