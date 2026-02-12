#!/usr/bin/env python3
import json
import time
import hmac
import hashlib
import requests
import uuid
from datetime import datetime, timedelta, timezone
import jwt

BRYAN_LICK_KEY = "306acec422fb5697854f89bce9cf2829f243bd6a7df7aca781ad7654a47e6885"
JWT_SECRET = "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade"


def generate_jwt():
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
        "jti": f"prod-internal-{int(time.time())}",
    }
    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")


def generate_universal_lick(payload_dict, signer_id="bryan-maiden"):
    payload_json = json.dumps(payload_dict, separators=(",", ":"), sort_keys=True)
    timestamp = str(int(time.time()))
    nonce = uuid.uuid4().hex
    canonical = f"{payload_json}|{timestamp}|{nonce}|{signer_id}"
    key = BRYAN_LICK_KEY.encode("utf-8")
    signature = hmac.new(key, canonical.encode("utf-8"), hashlib.sha256).digest()
    import base64

    signature_b64 = base64.b64encode(signature).decode("utf-8")
    return signature_b64, timestamp, nonce


def execute_transfer(name, amount, currency, uetr, beneficiary_name, swift):
    print(f"\n{'='*80}")
    print(f"🚀 {name}: {amount:,.2f} {currency}")
    print(f"{'='*80}")

    payload = {
        "fromVaultId": "INF-01-SOV",
        "toVaultId": f"{name.upper()}-VAULT",
        "amount": amount,
        "currency": currency,
        "uetr": uetr,
        "settlementMode": "T+0",
        "escrowEnabled": True,
        "blockchainAnchoring": True,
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

    # Try internal service first
    try:
        print(
            "  Trying internal service: http://korenet-api.korenet.svc.cluster.local/api/transfer/vault-to-vault"
        )
        response = requests.post(
            "http://korenet-api.korenet.svc.cluster.local/api/transfer/vault-to-vault",
            headers=headers,
            json=payload,
            timeout=30,
        )
        print(f"  Status: {response.status_code}")
        print(f"  Response: {response.text[:300]}")
        if response.status_code in [200, 201]:
            print(f"  ✅ SUCCESS")
            return True
    except Exception as e:
        print(f"  Internal service error: {e}")

    return False


# Execute all 6 transfers
transfers = [
    (
        "Barclays-5B-GBP",
        5000000000,
        "GBP",
        "0c9c8f6b-5055-48f4-a669-360b96bef861",
        "FOUNDATION THE ONE AND ONLY STAR",
        "BARCCHGG",
    ),
    (
        "Emirates-50M-USD",
        50000000,
        "USD",
        "879f9660-00ca-41d2-abfc-60181ef4e71e",
        "KHADIJA ISLAM PERFUME TRADING L.L.C",
        "MEBLAEAD",
    ),
    (
        "Emirates-25M-USD",
        25000000,
        "USD",
        "913af187-aaaf-4b96-9219-d7e7ead6616e",
        "KHADIJA ISLAM PERFUME TRADING L.L.C",
        "MEBLAEAD",
    ),
    (
        "Wells-Fargo-80M-USD",
        80000000,
        "USD",
        "d3bafcbd-06a5-4b0e-9126-68b4c619cdad",
        "IRON HORSE HOLDINGS LLC",
        "WFBIUS6S",
    ),
    (
        "JPMorgan-200M-USD",
        200000000,
        "USD",
        "e2fd7b1c-965d-4675-ada1-f96611f72f3a",
        "JPMORGAN CHASE BANK N.A.",
        "CHASUS33",
    ),
    (
        "BankOfAmerica-10M-USD",
        10000000,
        "USD",
        "dfef017d-c5b9-4c2d-8249-83c4da525398",
        "MEDIA LAW GROUP INC",
        "BOFAUS3N",
    ),
]

results = []
for name, amount, currency, uetr, beneficiary, swift in transfers:
    success = execute_transfer(name, amount, currency, uetr, beneficiary, swift)
    results.append((name, success))
    time.sleep(2)

print(f"\n{'='*80}")
print("📊 SUMMARY")
print(f"{'='*80}")
successful = sum(1 for _, s in results if s)
print(
    f"Total: {len(results)}, Successful: {successful}, Failed: {len(results)-successful}"
)
for name, success in results:
    print(f"  {'✅' if success else '❌'} {name}")
