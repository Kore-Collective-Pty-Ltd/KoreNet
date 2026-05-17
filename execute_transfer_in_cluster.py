#!/usr/bin/env python3
import datetime
import json
import os
import sys

import requests

AUTH_TOKEN = os.getenv("KORENET_PROD_TOKEN", os.getenv("JWT_BEARER", ""))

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
print("🚨 EXECUTING R500,000 EMERGENCY TRANSFER FROM CLUSTER")
print("=" * 80)
print(f"Amount: ZAR {transfer_data['amount']:,.2f}")
print(f"From: {transfer_data['vaultId']}")
print(
    f"To: {transfer_data['beneficiaryName']} - FNB {transfer_data['accountId']} (Branch: {transfer_data['branchCode']})"
)
print(f"Purpose: {transfer_data.get('reference', '')}")
print(f"API: {API_ENDPOINT}")
print("=" * 80)
print()

try:
    print("📡 Sending transfer request via cluster API...")

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {AUTH_TOKEN}",
    }

    response = requests.post(
        API_ENDPOINT, headers=headers, json=transfer_data, timeout=120
    )

    print(f"Status: {response.status_code}")
    print()

    if response.text:
        try:
            result = response.json()
            print("Response:")
            print(json.dumps(result, indent=2, default=str))
        except:
            print(f"Response: {response.text}")

    print()
    print("=" * 80)

    if response.status_code in [200, 201]:
        print("✅ TRANSFER SUCCESSFUL")
        print("=" * 80)
        sys.exit(0)
    else:
        print(f"⚠️ Transfer returned status {response.status_code}")
        print("=" * 80)
        sys.exit(1)

except Exception as e:
    print(f"❌ Error executing transfer: {e}")
    import traceback

    traceback.print_exc()
    sys.exit(1)
