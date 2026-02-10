#!/usr/bin/env python3
"""
Request Absa Bank Statement using Universal Settlement API with Universal LICK Authentication
Account: 1761052751
"""
import os
import json
import requests
import uuid
import hmac
import hashlib
import time
from datetime import datetime, timezone, timedelta

# Configuration
API_BASE_URL = "https://api.korenet.cloud/api"
KORENET_PROD_TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwiZW1haWwiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwibmFtZSI6IkJyeWFuIE1haWRlbiIsInJvbGUiOiJzdXBlcmFkbWluIiwicm9sZXMiOiJrb3JldmF1bHQud3JpdGUsdHJhbnNmZXJzLnJlYWQsdHJhbnNmZXJzLndyaXRlLGJsb2NrY2hhaW46cHJvZHVjdGlvbix2YXVsdDpjcmVhdGUsdHJhbnNmZXI6ZXhlY3V0ZSx2YXVsdF9hZG1pbjphY2Nlc3MiLCJpc3MiOiJrb3JlbmV0LmNsb3VkIiwiYXVkIjoiYXBpLmtvcmVuZXQuY2xvdWQiLCJpYXQiOjE3NjE0MzExNDcsImV4cCI6MTc2MTUxNzU0Nywic3VwZXJhZG1pbk92ZXJyaWRlIjp0cnVlfQ.vxhae-BiFqKVufNK5R25IytodxUUxx5p3LoHRXPNM20"

# LICK HMAC Key from appsettings.json
LICK_HMAC_KEY = "jxE9d4jkcblx1DHgQ3myWOzGSIgvikn1cB/8NpuRang="

print("=" * 80)
print("REQUESTING ABSA BANK STATEMENT - UNIVERSAL SETTLEMENT API")
print("=" * 80)
print(f"Account Number: 1761052751")
print(f"Bank: Absa Bank Limited (ABSAZAJJ)")
print(f"Date Range: Last 30 days")
print("=" * 80)

# Statement request payload
statement_request = {
    "accountNumber": "1761052751",
    "accountName": "KoreNet Absa Vault",
    "bankCode": "632005",
    "swiftCode": "ABSAZAJJ",
    "bankName": "Absa Bank Limited",
    "statementType": "FULL",
    "dateFrom": (datetime.now(timezone.utc) - timedelta(days=30)).isoformat(),
    "dateTo": datetime.now(timezone.utc).isoformat(),
    "includeBalance": True,
    "includeTransactions": True,
    "includePending": True,
    "format": "JSON",
    "requestor": "bryan@korenet.cloud",
    "requestId": str(uuid.uuid4()),
    "timestamp": datetime.now(timezone.utc).isoformat(),
}

# Generate LICK signature
payload_json = json.dumps(statement_request, separators=(",", ":"))
timestamp = str(int(time.time() * 1000))
canonical_string = payload_json + "\n" + timestamp

# HMAC-SHA256 signature
signature = hmac.new(
    LICK_HMAC_KEY.encode("utf-8"), canonical_string.encode("utf-8"), hashlib.sha256
).hexdigest()

print(f"\n🔐 LICK Authentication:")
print(f"  Timestamp: {timestamp}")
print(f"  Signature: {signature[:32]}...")

# Headers with Universal LICK authentication
headers = {
    "Authorization": f"Bearer {KORENET_PROD_TOKEN}",
    "Content-Type": "application/json",
    "X-KoreNet-Client": "universal-settlement/v1.0",
    "X-Request-ID": statement_request["requestId"],
    "x-lick-ts": timestamp,
    "x-lick-sig": signature,
    "x-sentinel-trace": str(uuid.uuid4()),
    "x-krpt-route": "universal-settlement",
    "idempotency_key": str(uuid.uuid4()),
    "audit_tags": "org=KORE,env=prod,team=treasury,operation=statement-request,bank=absa",
}

# Try multiple endpoints for statement request
endpoints = [
    "/v1/kcsa/investec-nostro-operations/statement",
    "/settlement/statement",
    "/universal-settlement/statement",
    "/banking/statement",
    "/accounts/statement",
]

print(f"\n🚀 Requesting Absa statement...")

success = False
for endpoint in endpoints:
    try:
        print(f"\n📡 Trying endpoint: {endpoint}")
        response = requests.post(
            f"{API_BASE_URL}{endpoint}",
            json=statement_request,
            headers=headers,
            timeout=60,
        )

        print(f"  Status Code: {response.status_code}")

        if response.status_code in [200, 201, 202]:
            result = response.json()
            print(f"\n✅ STATEMENT REQUEST SUCCESSFUL via {endpoint}")
            print(json.dumps(result, indent=2))

            # Save result
            output_file = f"absa_statement_1761052751_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
            with open(output_file, "w") as f:
                json.dump(
                    {
                        "success": True,
                        "endpoint": endpoint,
                        "account_number": "1761052751",
                        "bank": "Absa Bank",
                        "swift": "ABSAZAJJ",
                        "request_id": statement_request["requestId"],
                        "statement_data": result,
                        "timestamp": datetime.now(timezone.utc).isoformat(),
                    },
                    f,
                    indent=2,
                )
            print(f"\n📄 Statement saved to: {output_file}")

            # Display key information
            if isinstance(result, dict):
                if "balance" in result:
                    print(
                        f"\n💰 Account Balance: {result.get('balance', {}).get('amount', 'N/A')} {result.get('balance', {}).get('currency', 'ZAR')}"
                    )
                if "transactions" in result:
                    print(
                        f"📊 Transactions: {len(result.get('transactions', []))} found"
                    )
                if "statementUrl" in result:
                    print(f"📋 Statement URL: {result['statementUrl']}")

            success = True
            break

        else:
            print(f"  Response: {response.text[:200]}")

    except Exception as e:
        print(f"  Exception: {str(e)[:200]}")
        continue

if not success:
    print(f"\n❌ ALL ENDPOINTS FAILED")
    error_file = f"absa_statement_error_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
    with open(error_file, "w") as f:
        json.dump(
            {
                "success": False,
                "account_number": "1761052751",
                "endpoints_tried": endpoints,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
            f,
            indent=2,
        )
    print(f"\n📄 Error saved to: {error_file}")

print("\n" + "=" * 80)
print("STATEMENT REQUEST COMPLETE")
print("=" * 80)
