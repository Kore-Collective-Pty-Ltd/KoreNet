#!/usr/bin/env python3
import os
import requests
import json
import sys

AUTH_TOKEN = os.getenv("KORENET_PROD_TOKEN", "")

API_ENDPOINT = "http://korenet-korenet-api/api/Transfer/fnb-from-vault"

transfer_data = {
    "vaultId": "INVESTEC-NOSTRO-MARJORIE-20B",
    "accountId": "63143136273",
    "amount": 500000.00,
    "currency": "ZAR",
    "reference": "EMERGENCY FUNERAL - BUDDY MOTHER",
    "signers": ["general-benjii", "bryan-maiden"],
    "beneficiaryName": "BW MAIDEN",
    "beneficiaryBank": "FIRST NATIONAL BANK",
    "branchCode": "250655",
    "emergencyOverride": True,
    "productionMode": True,
}

print("=" * 80)
print("🚨 EXECUTING R500,000 EMERGENCY TRANSFER")
print("=" * 80)
print(f"From: {transfer_data['vaultId']}")
print(f"To: {transfer_data['beneficiaryName']} - FNB {transfer_data['accountId']}")
print(f"Amount: ZAR {transfer_data['amount']:,.2f}")
print("=" * 80)

try:
    response = requests.post(
        API_ENDPOINT,
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {AUTH_TOKEN}",
        },
        json=transfer_data,
        timeout=120,
    )

    print(f"\n✅ Status: {response.status_code}\n")

    if response.text:
        try:
            result = response.json()
            print(json.dumps(result, indent=2))
        except:
            print(response.text)

    sys.exit(0 if response.status_code in [200, 201] else 1)

except Exception as e:
    print(f"❌ Error: {e}")
    import traceback

    traceback.print_exc()
    sys.exit(1)
