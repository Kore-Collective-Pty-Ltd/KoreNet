#!/usr/bin/env python3
"""
Test LICK bypass behavior for /api/credit-facilities endpoint
"""

import os
import requests
import json

API_URL = "https://api.korenet.cloud/api/credit-facilities/register-and-fund"
PRODUCTION_JWT = os.environ["KORENET_SUPERADMIN_JWT"]

test_body = {
    "IoltaAccount": {
        "AccountName": "Test IOLTA",
        "Bank": "Capitec",
        "AccountNumber": "1053597150",
        "RoutingNumber": "470010",
        "SwiftCode": "CABLZAJJ"
    },
    "IoltaCreditLineAmount": 1000000000,
    "IoltaCreditLineCurrency": "ZAR"
}

print("="*80)
print("TEST 1: NO LICK HEADERS (only JWT)")
print("="*80)
headers1 = {
    "Authorization": f"Bearer {PRODUCTION_JWT}",
    "Content-Type": "application/json"
}
try:
    response1 = requests.post(API_URL, json=test_body, headers=headers1, timeout=10)
    print(f"Status Code: {response1.status_code}")
    print(f"Response: {response1.text[:500]}")
except Exception as e:
    print(f"Error: {e}")

print("\n" + "="*80)
print("TEST 2: BOGUS LICK HEADERS (should bypass if code is deployed)")
print("="*80)
headers2 = {
    "Authorization": f"Bearer {PRODUCTION_JWT}",
    "Content-Type": "application/json",
    "x-lick-ts": "1",
    "x-lick-sig": "bogus_signature_for_testing"
}
try:
    response2 = requests.post(API_URL, json=test_body, headers=headers2, timeout=10)
    print(f"Status Code: {response2.status_code}")
    print(f"Response: {response2.text[:500]}")
    print("\nIf this returns 401 'LICK authentication failed: invalid signature',")
    print("then the bypass at Program.cs:1124-1128 is NOT active in production.")
    print("\nIf this returns a different error (400/500 from controller),")
    print("then the bypass IS working and LICK validation was skipped.")
except Exception as e:
    print(f"Error: {e}")

print("\n" + "="*80)
print("TEST 3: Check if path matching might be the issue")
print("="*80)
print(f"Request URL: {API_URL}")
print(f"Expected path in middleware: /api/credit-facilities")
print(f"Actual path from URL: /api/credit-facilities/register-and-fund")
print(f"StartsWithSegments should match: YES")
