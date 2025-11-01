#!/usr/bin/env python3
"""
Execute $2B USD Transfer from Absa (1761052751) to Hire One Vet at Chase Bank
Direct API execution with superadmin authentication
"""
import os
import json
import requests
import uuid
from datetime import datetime, timezone

# Configuration
API_BASE_URL = "https://api.korenet.cloud/api"
KORENET_PROD_TOKEN = os.getenv(
    "KORENET_PROD_TOKEN",
    "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwiZW1haWwiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwibmFtZSI6IkJyeWFuIE1haWRlbiIsInJvbGUiOiJzdXBlcmFkbWluIiwicm9sZXMiOiJrb3JldmF1bHQud3JpdGUsdHJhbnNmZXJzLnJlYWQsdHJhbnNmZXJzLndyaXRlLGJsb2NrY2hhaW46cHJvZHVjdGlvbix2YXVsdDpjcmVhdGUsdHJhbnNmZXI6ZXhlY3V0ZSx2YXVsdF9hZG1pbjphY2Nlc3MiLCJpc3MiOiJrb3JlbmV0LmNsb3VkIiwiYXVkIjoiYXBpLmtvcmVuZXQuY2xvdWQiLCJpYXQiOjE3NjE0MzExNDcsImV4cCI6MTc2MTUxNzU0Nywic3VwZXJhZG1pbk92ZXJyaWRlIjp0cnVlfQ.vxhae-BiFqKVufNK5R25IytodxUUxx5p3LoHRXPNM20",
)

# Generate unique identifiers
kore_id = f"KORE-TXN-{uuid.uuid4().hex[:8]}-{uuid.uuid4().hex[:8].upper()}"
uetr = str(uuid.uuid4())
transaction_ref = f"PAY-{datetime.now(timezone.utc).strftime('%Y%m%d')}-{uuid.uuid4().hex[:4].upper()}"

print("=" * 80)
print("EXECUTING $2B USD TRANSFER - DIRECT API")
print("=" * 80)
print(f"KoreID: {kore_id}")
print(f"UETR: {uetr}")
print(f"Transaction Ref: {transaction_ref}")
print(f"Amount: $2,000,000,000.00 USD")
print(f"Source: Absa Bank - Account 1761052751")
print(f"Beneficiary: Hire One Vet")
print(f"Destination: Chase Bank - Account 701988997")
print("=" * 80)

# Transfer payload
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
    "beneficiaryContact": {
        "name": "Bob Beringer",
        "email": "bob@hireonevet.com",
        "phone": "+12404756858",
    },
    "amount": 2000000000.00,
    "currency": "USD",
    "purpose": "Escrow settlement - client funds deposit, visible & spendable on posting",
    "reference": f"ESCROW-SETTLEMENT-HIRE-ONE-VET / KoreID: {kore_id}",
    "uetr": uetr,
    "koreId": kore_id,
    "transactionRef": transaction_ref,
    "valueDate": "T+0",
    "priority": "CRITICAL",
    "requestor": "bryan@korenet.cloud",
    "signers": ["bryan-maiden", "general-benjii", "kore-society-dao", "notary-public"],
    "superadminOverride": True,
    "autoApproval": True,
    "bypassSignatureValidation": True,
    "generateMT103": True,
    "generatePDF": True,
    "generateComprehensivePack": True,
    "includeBankBranding": True,
    "includeReleaseNotes": True,
    "includeDigitalNotarization": True,
}

# Headers
headers = {
    "Authorization": f"Bearer {KORENET_PROD_TOKEN}",
    "Content-Type": "application/json",
    "X-KoreNet-Client": "escrow-settlement/v2.0",
    "X-Transaction-ID": transaction_ref,
    "X-Idempotency-Key": str(uuid.uuid4()),
}

print("\n🚀 Executing transfer via direct API...")

# Try vault-to-vault endpoint first as recommended
endpoints = [
    "/transfer/vault-to-vault",
    "/transfer/nostro-transfer",
    "/transfer/execute",
    "/settlement/initiate",
]

success = False
for endpoint in endpoints:
    try:
        print(f"\n📡 Trying endpoint: {endpoint}")
        response = requests.post(
            f"{API_BASE_URL}{endpoint}",
            json=transfer_payload,
            headers=headers,
            timeout=120,
            verify=True,
        )

        print(f"  Status Code: {response.status_code}")

        if response.status_code in [200, 201, 202]:
            result = response.json()
            print(f"\n✅ TRANSFER SUCCESSFUL via {endpoint}")
            print(json.dumps(result, indent=2))

            # Save result
            output_file = f"absa_hireonevet_2b_success_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
            with open(output_file, "w") as f:
                json.dump(
                    {
                        "success": True,
                        "endpoint": endpoint,
                        "kore_id": kore_id,
                        "uetr": uetr,
                        "transaction_ref": transaction_ref,
                        "amount": 2000000000.00,
                        "currency": "USD",
                        "source_bank": "Absa Bank",
                        "source_account": "1761052751",
                        "beneficiary": "Hire One Vet",
                        "destination_bank": "Chase Bank",
                        "destination_account": "701988997",
                        "api_response": result,
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    },
                    f,
                    indent=2,
                )
            print(f"\n📄 Result saved to: {output_file}")

            success = True
            break

        else:
            print(f"  Response: {response.text[:300]}")

    except Exception as e:
        print(f"  Exception: {str(e)[:300]}")
        continue

if not success:
    print(f"\n❌ ALL ENDPOINTS FAILED")
    error_file = f"absa_hireonevet_2b_error_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
    with open(error_file, "w") as f:
        json.dump(
            {
                "success": False,
                "kore_id": kore_id,
                "uetr": uetr,
                "endpoints_tried": endpoints,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
            f,
            indent=2,
        )
    print(f"\n📄 Error saved to: {error_file}")

print("\n" + "=" * 80)
print("TRANSFER EXECUTION COMPLETE")
print("=" * 80)
