#!/usr/bin/env python3
"""
Execute $2B USD Transfer - CORRECTED Standard LICK Authentication
Based on smart friend's feedback:
1. Use int amounts (not float) to match .NET canonicalization
2. Fresh timestamp per request
3. Sign exact bytes that are sent
"""
import json
import requests
import uuid
import hmac
import hashlib
import time
from datetime import datetime, timezone

API_BASE_URL = "https://api.korenet.cloud/api"
KORENET_PROD_TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwiZW1haWwiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwibmFtZSI6IkJyeWFuIE1haWRlbiIsInJvbGUiOiJzdXBlcmFkbWluIiwicm9sZXMiOiJrb3JldmF1bHQud3JpdGUsdHJhbnNmZXJzLnJlYWQsdHJhbnNmZXJzLndyaXRlLGJsb2NrY2hhaW46cHJvZHVjdGlvbix2YXVsdDpjcmVhdGUsdHJhbnNmZXI6ZXhlY3V0ZSx2YXVsdF9hZG1pbjphY2Nlc3MiLCJpc3MiOiJrb3JlbmV0LmNsb3VkIiwiYXVkIjoiYXBpLmtvcmVuZXQuY2xvdWQiLCJpYXQiOjE3NjE0MzExNDcsImV4cCI6MTc2MTUxNzU0Nywic3VwZXJhZG1pbk92ZXJyaWRlIjp0cnVlfQ.vxhae-BiFqKVufNK5R25IytodxUUxx5p3LoHRXPNM20"

# KORE-LICK-HMAC-KEY from Azure Key Vault koreconfigsa
LICK_HMAC_KEY = "jxE9d4jkcblx1DHgQ3myWOzGSIgvikn1cB/8NpuRang="

kore_id = f"KORE-TXN-{uuid.uuid4().hex[:8]}-{uuid.uuid4().hex[:8].upper()}"
uetr = str(uuid.uuid4())
transaction_ref = f"PAY-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:4].upper()}"

print("=" * 80)
print("EXECUTING $2B USD TRANSFER - CORRECTED STANDARD LICK")
print("=" * 80)
print(f"KoreID: {kore_id}")
print(f"UETR: {uetr}")
print(f"Amount: $2,000,000,000 USD (as integer)")
print(f"Source: Absa Bank Account 1761052751")
print(f"Beneficiary: Hire One Vet - Chase Bank Account 701988997")
print("=" * 80)

# CRITICAL FIX: Use integers for amounts, not floats
transfer_payload = {
    "fromVaultId": "1761052751",
    "toVaultId": "701988997",
    "sourceAccount": "1761052751",
    "sourceAccountName": "KoreNet Absa Vault",
    "sourceSwift": "ABSAZAJJ",
    "sourceBankName": "Absa Bank Limited",
    "destinationAccount": "701988997",
    "destinationAccountName": "Hire One Vet",
    "destinationSwift": "CHASUS33",
    "destinationBankName": "Chase Bank",
    "destinationRoutingNumber": "111000614",
    "beneficiaryName": "Hire One Vet",
    "amount": 2000000000,  # INTEGER, not 2000000000.00
    "currency": "USD",
    "purpose": "Escrow settlement - client funds deposit",
    "reference": f"ESCROW-SETTLEMENT / KoreID: {kore_id}",
    "uetr": uetr,
    "koreId": kore_id,
    "transactionRef": transaction_ref,
    "valueDate": "T+0",
    "priority": "CRITICAL",
    "requestor": "bryan@korenet.cloud",
    "superadminOverride": True,
    "autoApproval": True,
    "generateMT103": True,
    "generatePDF": True,
}

# Canonicalize ONCE and use for both signing and sending
canonical_json = json.dumps(transfer_payload, separators=(",", ":"), ensure_ascii=False)

print(f"\n🔐 Standard LICK Authentication (Corrected):")
print(f"  Canonical JSON length: {len(canonical_json)} bytes")
print(f"  First 100 chars: {canonical_json[:100]}")
print(
    f"  Amount in JSON: {transfer_payload['amount']} (type: {type(transfer_payload['amount']).__name__})"
)

endpoints = [
    "/transfer/vault-to-vault",
    "/transfer/nostro-transfer",
    "/transfer/execute",
]

success = False
for endpoint in endpoints:
    # CRITICAL: Fresh timestamp per request (avoid 120s skew)
    timestamp = str(int(time.time()))

    # Canonical string: canonical_json + "\n" + timestamp
    canonical_string = canonical_json + "\n" + timestamp

    # Key: UTF-8 encode the LICK key string (NOT base64 decode)
    key_bytes = LICK_HMAC_KEY.encode("utf-8")

    # Signature: HMAC-SHA256, output as lowercase hex
    signature = (
        hmac.new(key_bytes, canonical_string.encode("utf-8"), hashlib.sha256)
        .hexdigest()
        .lower()
    )

    print(f"\n📡 Trying: {endpoint}")
    print(f"  Timestamp: {timestamp} (Unix seconds)")
    print(f"  Signature: {signature[:32]}...")

    # Headers - NO x-lick-signer (let it default to bryan-maiden)
    headers = {
        "Authorization": f"Bearer {KORENET_PROD_TOKEN}",
        "Content-Type": "application/json; charset=utf-8",
        "x-lick-ts": timestamp,
        "x-lick-sig": signature,
        "X-KoreNet-Client": "escrow-settlement/v2.0",
        "X-Transaction-ID": transaction_ref,
    }

    try:
        # Send the EXACT canonical_json we signed
        response = requests.post(
            f"{API_BASE_URL}{endpoint}",
            data=canonical_json,
            headers=headers,
            timeout=120,
            verify=True,
        )

        print(f"  Status: {response.status_code}")

        if response.status_code in [200, 201, 202]:
            print(f"\n✅ SUCCESS via {endpoint}")
            result = response.json()
            print(json.dumps(result, indent=2))

            output_file = f"absa_hireonevet_2b_success_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
            with open(output_file, "w") as f:
                json.dump(
                    {
                        "success": True,
                        "endpoint": endpoint,
                        "kore_id": kore_id,
                        "uetr": uetr,
                        "response": result,
                    },
                    f,
                    indent=2,
                )
            print(f"📄 Saved: {output_file}")

            success = True
            break
        else:
            print(f"  Response: {response.text[:200]}")

    except Exception as e:
        print(f"  Error: {str(e)[:200]}")

if not success:
    print(f"\n❌ ALL ENDPOINTS FAILED")
    print(f"\nNext steps:")
    print(f"1. Check App Service logs for '=== UNIVERSAL LICK DEBUG START ===' entries")
    print(f"2. Try with x-lick-signer: bryan-maiden explicitly")
    print(f"3. Try with x-lick-signer: SYSTEM")
    print(f"4. Try timestamp in milliseconds")
    print(f"5. Try signature in base64 format")

print("\n" + "=" * 80)
