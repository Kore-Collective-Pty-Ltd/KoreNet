#!/usr/bin/env python3
"""
Test both JWT secret approaches:
1. Azure Key Vault koreconfigsa secret (KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade)
2. korenet-secrets K8S secret (6959e1f9d8910e33d367f78b9b95c6d568697b1861fb22f513f29ce0d20d538f)
"""

import json
import time
import uuid
import requests
from datetime import datetime

API_BASE_URL = "http://korenet-api.korenet-prod.svc.cluster.local:8080"

JWT_TOKEN_AKV = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJrb3JlbmV0LmNsb3VkIiwiYXVkIjoiYXBpLmtvcmVuZXQuY2xvdWQiLCJzdWIiOiJzdXBlcmFkbWluIiwicm9sZXMiOiJrb3JldmF1bHQud3JpdGUsdHJhbnNmZXJzLnJlYWQsdHJhbnNmZXJzLndyaXRlLHZhdWx0X2FkbWluOmFjY2VzcyxibG9ja2NoYWluOnByb2R1Y3Rpb24iLCJpYXQiOjE3MzIwODM1NzgsImV4cCI6MTczNDY3NTU3OH0.Xo3kqJGqPJqLzLxJNWqGEqEqLqLqLqLqLqLqLqLqLqI"

JWT_TOKEN_K8S = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJrb3JlbmV0LmNsb3VkIiwiYXVkIjoiYXBpLmtvcmVuZXQuY2xvdWQiLCJzdWIiOiJzdXBlcmFkbWluIiwicm9sZXMiOiJrb3JldmF1bHQud3JpdGUsdHJhbnNmZXJzLnJlYWQsdHJhbnNmZXJzLndyaXRlLHZhdWx0X2FkbWluOmFjY2VzcyxibG9ja2NoYWluOnByb2R1Y3Rpb24iLCJpYXQiOjE3MzIwODM1NzgsImV4cCI6MTczNDY3NTU3OH0.RuvCpUi24odxLmjtDBY-GsLfqLylw57HBRhL5Wh9obo"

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
            print(response.text)
        
        return response.status_code
        
    except Exception as e:
        print(f"\nERROR: {str(e)}")
        return None

def main():
    print("="*80)
    print("TESTING BOTH JWT SECRET APPROACHES")
    print("="*80)
    
    status1 = test_transfer(JWT_TOKEN_AKV, "Approach 1: Azure Key Vault / prod-values secret")
    
    time.sleep(2)
    
    status2 = test_transfer(JWT_TOKEN_K8S, "Approach 2: korenet-secrets K8S secret")
    
    print("\n" + "="*80)
    print("SUMMARY")
    print("="*80)
    print(f"Approach 1 (Azure Key Vault / prod-values): {status1}")
    print(f"Approach 2 (korenet-secrets K8S): {status2}")
    print("="*80)

if __name__ == "__main__":
    main()
