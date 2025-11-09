#!/usr/bin/env python3
"""
Authentication Diagnosis Script
Tests various authentication methods and captures detailed error information
"""
import requests
import json
from datetime import datetime

API_BASE = "https://api.korenet.cloud/api"

print("="*80)
print("AUTHENTICATION DIAGNOSIS")
print("="*80)
print(f"Timestamp: {datetime.now().isoformat()}")
print(f"API Base: {API_BASE}")
print()

# Test 1: AllowAnonymous endpoint (no auth)
print("TEST 1: AllowAnonymous endpoint (no authentication)")
print("-" * 80)
try:
    response = requests.post(f"{API_BASE}/AutoApproval/process-bryan-benjii-approvals", timeout=10)
    print(f"Status Code: {response.status_code}")
    print(f"Headers: {dict(response.headers)}")
    if 'WWW-Authenticate' in response.headers:
        print(f"WWW-Authenticate: {response.headers['WWW-Authenticate']}")
    print(f"Response: {response.text[:500]}")
except Exception as e:
    print(f"Error: {e}")
print()

# Test 2: JWT Bearer token
print("TEST 2: JWT Bearer token (production secret)")
print("-" * 80)
import jwt
from datetime import timedelta, timezone

now = datetime.now(timezone.utc)
payload = {
    "iss": "korenet.cloud",
    "aud": "api.korenet.cloud",
    "exp": now + timedelta(hours=48),
    "iat": now,
    "sub": "superadmin@korenet.cloud",
    "email": "superadmin@korenet.cloud",
    "name": "Superadmin",
    "roles": "korevault.write,transfers.read,transfers.write,blockchain:production,vault_admin:access,vault:create,transfer:execute"
}

# Try the production secret from Program.cs default
jwt_secret = "korenet-JWT-Secret-Key-2024-Production-Grade"
token = jwt.encode(payload, jwt_secret, algorithm="HS256")

headers = {
    "Authorization": f"Bearer {token}",
    "Content-Type": "application/json"
}

try:
    response = requests.post(f"{API_BASE}/AutoApproval/process-bryan-benjii-approvals", headers=headers, timeout=10)
    print(f"Status Code: {response.status_code}")
    if 'WWW-Authenticate' in response.headers:
        print(f"WWW-Authenticate: {response.headers['WWW-Authenticate']}")
    print(f"Response: {response.text[:500]}")
except Exception as e:
    print(f"Error: {e}")
print()

# Test 3: JWT Bearer token with X-KoreNet-Client header
print("TEST 3: JWT Bearer + X-KoreNet-Client header")
print("-" * 80)
headers["X-KoreNet-Client"] = "escrow-release/v1.2"

try:
    response = requests.post(f"{API_BASE}/AutoApproval/process-bryan-benjii-approvals", headers=headers, timeout=10)
    print(f"Status Code: {response.status_code}")
    if 'WWW-Authenticate' in response.headers:
        print(f"WWW-Authenticate: {response.headers['WWW-Authenticate']}")
    print(f"Response: {response.text[:500]}")
except Exception as e:
    print(f"Error: {e}")
print()

# Test 4: Try FNB endpoint with JWT
print("TEST 4: FNB bank transfer endpoint with JWT")
print("-" * 80)
payload_data = {
    "amount": 50000.00,
    "currency": "ZAR",
    "beneficiaryAccount": "63143136273",
    "beneficiaryName": "BW Maiden",
    "bankName": "First National Bank",
    "branchCode": "250655",
    "swiftCode": "FIRNZAJJ"
}

try:
    response = requests.post(f"{API_BASE}/InstitutionalVault/fnb/bank-transfer", 
                            json=payload_data, headers=headers, timeout=10)
    print(f"Status Code: {response.status_code}")
    if 'WWW-Authenticate' in response.headers:
        print(f"WWW-Authenticate: {response.headers['WWW-Authenticate']}")
    print(f"Response: {response.text[:500]}")
except Exception as e:
    print(f"Error: {e}")
print()

print("="*80)
print("DIAGNOSIS COMPLETE")
print("="*80)
