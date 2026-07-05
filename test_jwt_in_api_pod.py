#!/usr/bin/env python3
"""
Test both JWT approaches with SHA256-hashed secrets from API pod
"""

import json
import time
import uuid

try:
    import requests
    print("✓ requests library available")
except ImportError:
    print("✗ requests library NOT available")
    exit(1)

API_BASE_URL = "http://api.korenet.cloud"

JWT_TOKEN_AKV = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJrb3JlbmV0LmNsb3VkIiwiYXVkIjoiYXBpLmtvcmVuZXQuY2xvdWQiLCJzdWIiOiJzdXBlcmFkbWluIiwicm9sZXMiOiJrb3JldmF1bHQud3JpdGUsdHJhbnNmZXJzLnJlYWQsdHJhbnNmZXJzLndyaXRlLHZhdWx0X2FkbWluOmFjY2VzcyxibG9ja2NoYWluOnByb2R1Y3Rpb24iLCJpYXQiOjE3NjM2MTYyNzgsImV4cCI6MTc2NjIwODI3OH0.vnlP_FRwLsDibW8H0fapXe_MUErT2dM1dJX77D16wu4"

JWT_TOKEN_K8S = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJrb3JlbmV0LmNsb3VkIiwiYXVkIjoiYXBpLmtvcmVuZXQuY2xvdWQiLCJzdWIiOiJzdXBlcmFkbWluIiwicm9sZXMiOiJrb3JldmF1bHQud3JpdGUsdHJhbnNmZXJzLnJlYWQsdHJhbnNmZXJzLndyaXRlLHZhdWx0X2FkbWluOmFjY2VzcyxibG9ja2NoYWluOnByb2R1Y3Rpb24iLCJpYXQiOjE3NjM2MTYyNzgsImV4cCI6MTc2NjIwODI3OH0.e1Zdl0Hp2NfDrCrshArEnm1_njjiHJliaTkOkHqs9y4"

def test_transfer(jwt_token, approach_name):
    """Test a simple transfer with given JWT token"""
    print(f"\n{'='*80}")
    print(f"TESTING: {approach_name}")
    print(f"{'='*80}")
    
    trace_id = str(uuid.uuid4())
    
    payload = {
        "FromVaultId": "sohar-bank-oman-reserve-vault",
        "ToIban": "BE44967234903145",
        "Amount": 5000000.00,
        "Currency": "EUR",
        "RemittanceInfo": "Payroll",
        "BeneficiaryName": "Kings Queens TV Ltd",
        "BeneficiaryBic": "TRWIBEB1XXX",
        "Signers": ["BW Maiden Governor", "General Benjii", "Kore Society Sovereign DAO Cooperative", "Notary Public"]
    }
    
    body_json = json.dumps(payload, separators=(',', ':'))
    
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {jwt_token}",
        "X-Internal-Call": "1",
        "x-sentinel-trace": trace_id,
        "x-krpt-route": "korenet-production",
        "idempotency_key": str(uuid.uuid4())
    }
    
    print(f"Endpoint: {API_BASE_URL}/api/Transfer/iban-transfer")
    print(f"JWT Token (first 50 chars): {jwt_token[:50]}...")
    
    try:
        response = requests.post(
            f"{API_BASE_URL}/api/Transfer/iban-transfer",
            headers=headers,
            data=body_json,
            timeout=60
        )
        
        print(f"\nRESPONSE: {response.status_code}")
        print(f"Headers: {dict(response.headers)}")
        print(f"\nBody:")
        try:
            print(json.dumps(response.json(), indent=2))
        except:
            print(response.text[:500])
        
        return response.status_code
        
    except Exception as e:
        print(f"\nERROR: {str(e)}")
        return None

def main():
    print("="*80)
    print("TESTING JWT WITH SHA256-HASHED SECRETS FROM API POD")
    print("="*80)
    
    status1 = test_transfer(JWT_TOKEN_AKV, "Approach 1: Azure Key Vault / prod-values (SHA256-hashed)")
    
    time.sleep(2)
    
    status2 = test_transfer(JWT_TOKEN_K8S, "Approach 2: korenet-secrets K8S (SHA256-hashed)")
    
    print("\n" + "="*80)
    print("SUMMARY")
    print("="*80)
    print(f"Approach 1 (Azure Key Vault / prod-values SHA256-hashed): {status1}")
    print(f"Approach 2 (korenet-secrets K8S SHA256-hashed): {status2}")
    
    if status1 == 200:
        print("\n✓ APPROACH 1 WORKS - Use Azure Key Vault secret")
    elif status2 == 200:
        print("\n✓ APPROACH 2 WORKS - Use korenet-secrets K8S secret")
    elif status1 and status1 != 401:
        print(f"\n⚠ APPROACH 1 passed auth (not 401) - status {status1}")
    elif status2 and status2 != 401:
        print(f"\n⚠ APPROACH 2 passed auth (not 401) - status {status2}")
    else:
        print("\n✗ BOTH APPROACHES FAILED")
    
    print("="*80)

if __name__ == "__main__":
    main()
