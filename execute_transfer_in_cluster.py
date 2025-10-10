#!/usr/bin/env python3
import requests
import json
import datetime
import sys

AUTH_TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJrb3JlbmV0LmNsb3VkIiwiYXVkIjoiYXBpLmtvcmVuZXQuY2xvdWQiLCJleHAiOjE3NjAzNjI3OTEsImlhdCI6MTc2MDEwMzU5MSwibmJmIjoxNzYwMTAzNTkxLCJzdWIiOiJnZW5lcmFsLWJlbmppaSIsIm5hbWUiOiJHZW5lcmFsIEJlbmppaSIsImVtYWlsIjoiYmVuamlpQGtvcmVuZXQuY2xvdWQiLCJyb2xlIjoic3VwZXJhZG1pbiIsInJvbGVzIjoia29yZXZhdWx0LndyaXRlLHRyYW5zZmVycy5yZWFkLHRyYW5zZmVycy53cml0ZSxwZGYudmlldyxrb3JldmF1bHQucmVhZCxhZG1pbi5hY2Nlc3MsdmF1bHRfYWRtaW4uYWNjZXNzLGZvcmNlZF9jcmVkaXQuZXhlY3V0ZSIsInBlcm1pc3Npb25zIjoidmF1bHQ6Y3JlYXRlLHZhdWx0OnJlYWQsdmF1bHQ6dXBkYXRlLHZhdWx0OmRlbGV0ZSx0cmFuc2ZlcjpleGVjdXRlLHRyYW5zZmVyOnJlYWQsdHJhbnNmZXI6YXBwcm92ZSxibG9ja2NoYWluOnByb2R1Y3Rpb24sYWRtaW46YWNjZXNzLHZhdWx0X2FkbWluOmFjY2Vzcyxmb3JjZWRfY3JlZGl0OmV4ZWN1dGUsZW1lcmdlbmN5Om92ZXJyaWRlIiwidmF1bHRfYWNjZXNzIjpbIioiXSwiYmxvY2tjaGFpbl9tb2RlIjoiUFJPRFVDVElPTiIsInRyYW5zZmVyX2F1dGhvcml0eSI6InN1cGVyYWRtaW4iLCJtdWx0aV9zaWduYXR1cmVfb3ZlcnJpZGUiOnRydWUsImZvcmNlX2NyZWRpdF9lbmFibGVkIjp0cnVlLCJlbWVyZ2VuY3lfb3ZlcnJpZGUiOnRydWV9.1PNqBgPqxnrtbrE1CFiVVcHjR3DkJ2aDZllJK74pOM8"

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
    "productionMode": True
}

print("=" * 80)
print("🚨 EXECUTING R500,000 EMERGENCY TRANSFER FROM CLUSTER")
print("=" * 80)
print(f"Amount: ZAR {transfer_data['amount']:,.2f}")
print(f"From: {transfer_data['vaultId']}")
print(f"To: {transfer_data['beneficiaryName']} - FNB {transfer_data['accountId']} (Branch: {transfer_data['branchCode']})")
print(f"Purpose: {transfer_data['reference']}")
print(f"API: {API_ENDPOINT}")
print("=" * 80)
print()

try:
    print("📡 Sending transfer request via cluster API...")
    
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {AUTH_TOKEN}"
    }
    
    response = requests.post(
        API_ENDPOINT,
        headers=headers,
        json=transfer_data,
        timeout=120
    )
    
    print(f"Status: {response.status_code}")
    print()
    
    if response.text:
        try:
            result = response.json()
            print("Response:")
            print(json.dumps(result, indent=2))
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
