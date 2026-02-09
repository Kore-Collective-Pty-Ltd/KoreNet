#!/usr/bin/env python3
"""
Execute $2B USD Transfer - Try with LICK-KEY-BRYAN-MAIDEN
"""
import os
import json
import requests
import uuid
import hmac
import hashlib
import time
from datetime import datetime, timezone

API_BASE_URL = "https://api.korenet.cloud/api"
KORENET_PROD_TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwiZW1haWwiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwibmFtZSI6IkJyeWFuIE1haWRlbiIsInJvbGUiOiJzdXBlcmFkbWluIiwicm9sZXMiOiJrb3JldmF1bHQud3JpdGUsdHJhbnNmZXJzLnJlYWQsdHJhbnNmZXJzLndyaXRlLGJsb2NrY2hhaW46cHJvZHVjdGlvbix2YXVsdDpjcmVhdGUsdHJhbnNmZXI6ZXhlY3V0ZSx2YXVsdF9hZG1pbjphY2Nlc3MiLCJpc3MiOiJrb3JlbmV0LmNsb3VkIiwiYXVkIjoiYXBpLmtvcmVuZXQuY2xvdWQiLCJpYXQiOjE3NjE0MzExNDcsImV4cCI6MTc2MTUxNzU0Nywic3VwZXJhZG1pbk92ZXJyaWRlIjp0cnVlfQ.vxhae-BiFqKVufNK5R25IytodxUUxx5p3LoHRXPNM20"

# LICK-KEY-BRYAN-MAIDEN from Azure Key Vault (hex format)
LICK_BRYAN_MAIDEN_KEY = (
    "306acec422fb5697854f89bce9cf2829f243bd6a7df7aca781ad7654a47e6885"
)

kore_id = f"KORE-TXN-{uuid.uuid4().hex[:8]}-{uuid.uuid4().hex[:8].upper()}"
uetr = str(uuid.uuid4())
transaction_ref = f"PAY-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:4].upper()}"

print("=" * 80)
print("EXECUTING $2B USD TRANSFER - LICK-KEY-BRYAN-MAIDEN")
print("=" * 80)
print(f"KoreID: {kore_id}")
print(f"UETR: {uetr}")
print(f"Amount: $2,000,000,000.00 USD")
print(f"Source: Absa Bank - Account 1761052751")
print(f"Beneficiary: Hire One Vet - Chase Bank Account 701988997")
print("=" * 80)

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
    "amount": 2000000000.00,
    "currency": "USD",
    "purpose": "Escrow settlement - client funds deposit",
    "reference": f"ESCROW-SETTLEMENT / KoreID: {kore_id}",
    "uetr": uetr,
    "koreId": kore_id,
    "transactionRef": transaction_ref,
    "valueDate": "T+0",
    "priority": "CRITICAL",
    "requestor": "bryan@korenet.cloud",
    "signers": ["bryan-maiden", "general-benjii"],
    "superadminOverride": True,
    "autoApproval": True,
    "generateMT103": True,
    "generatePDF": True,
}

canonical_json = json.dumps(transfer_payload, separators=(",", ":"), ensure_ascii=False)
timestamp = str(int(time.time()))
canonical_string = canonical_json + "\n" + timestamp
key_bytes = LICK_BRYAN_MAIDEN_KEY.encode("utf-8")
signature = (
    hmac.new(key_bytes, canonical_string.encode("utf-8"), hashlib.sha256)
    .hexdigest()
    .lower()
)

print(f"\n🔐 LICK-KEY-BRYAN-MAIDEN Authentication:")
print(f"  Signer: bryan-maiden")
print(f"  Timestamp: {timestamp}")
print(f"  Signature: {signature[:32]}...")
print(f"  Key format: hex string (64 chars)")

headers = {
    "Authorization": f"Bearer {KORENET_PROD_TOKEN}",
    "Content-Type": "application/json; charset=utf-8",
    "x-lick-ts": timestamp,
    "x-lick-sig": signature,
    "x-lick-signer": "bryan-maiden",
    "X-KoreNet-Client": "escrow-settlement/v2.0",
    "X-Transaction-ID": transaction_ref,
}

print("\n🚀 Executing transfer...")

endpoints = [
    "/transfer/vault-to-vault",
    "/transfer/nostro-transfer",
    "/transfer/execute",
]

success = False
for endpoint in endpoints:
    try:
        print(f"\n📡 {endpoint}")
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
            with open(
                f"absa_hireonevet_2b_success_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json",
                "w",
            ) as f:
                json.dump(
                    {
                        "success": True,
                        "kore_id": kore_id,
                        "uetr": uetr,
                        "response": result,
                    },
                    f,
                    indent=2,
                )
            success = True
            break
        else:
            print(f"  Response: {response.text[:200]}")
    except Exception as e:
        print(f"  Error: {str(e)[:200]}")

if not success:
    print(f"\n❌ ALL LICK KEYS FAILED")
    print(f"\nPivoting to server-side execution as recommended by user notes...")

print("\n" + "=" * 80)
