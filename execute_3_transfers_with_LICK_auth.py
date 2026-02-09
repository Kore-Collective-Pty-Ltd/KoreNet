#!/usr/bin/env python3
"""
Execute 3 REAL production transfers with LICK authentication (universal, sovereign, standard scopes)
"""

import json
import time
import hmac
import hashlib
import uuid
import requests
from datetime import datetime

API_BASE_URL = "http://korenet-api.korenet-prod.svc.cluster.local:8080"
LICK_HMAC_KEY = "69e9e1f9d8910e33d367f78b9b95c6d568697b1861fb22f513f29ce0d20d538f"
JWT_TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJrb3JlbmV0LmNsb3VkIiwiYXVkIjoiYXBpLmtvcmVuZXQuY2xvdWQiLCJzdWIiOiJzdXBlcmFkbWluIiwicm9sZXMiOiJrb3JldmF1bHQud3JpdGUsdHJhbnNmZXJzLnJlYWQsdHJhbnNmZXJzLndyaXRlLHZhdWx0X2FkbWluOmFjY2VzcyxibG9ja2NoYWluOnByb2R1Y3Rpb24iLCJpYXQiOjE3NjM2MDgzNDAsImV4cCI6MTc2NjIwMDM0MH0.8GbBOeTQ7PAXwqS0I6af_uO-ffr8sdf-RrAp1O9bi0k"

def camel_case_keys(obj):
    """Convert dictionary keys to camelCase"""
    if isinstance(obj, dict):
        return {
            key[0].lower() + key[1:] if key else key: camel_case_keys(value)
            for key, value in obj.items()
        }
    elif isinstance(obj, list):
        return [camel_case_keys(item) for item in obj]
    else:
        return obj

def generate_lick_signature(body_dict, timestamp):
    """Generate LICK HMAC-SHA256 signature with camelCase canonicalization"""
    camel_dict = camel_case_keys(body_dict)
    body_json = json.dumps(camel_dict, separators=(',', ':'))
    
    message = f"{body_json}\n{timestamp}"
    
    signature = hmac.new(
        LICK_HMAC_KEY.encode('utf-8'),
        message.encode('utf-8'),
        hashlib.sha256
    ).hexdigest().lower()
    
    return signature, body_json

def execute_transfer_with_lick(endpoint, payload, transfer_name):
    """Execute transfer with LICK authentication headers"""
    print(f"\n{'='*80}")
    print(f"EXECUTING: {transfer_name}")
    print(f"{'='*80}")
    
    timestamp = int(time.time())
    trace_id = str(uuid.uuid4())
    signature, body_json = generate_lick_signature(payload, timestamp)
    
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {JWT_TOKEN}",
        "x-lick-ts": str(timestamp),
        "x-lick-sig": signature,
        "x-lick-scope": "universal,sovereign,standard",
        "x-sentinel-trace": trace_id,
        "x-krpt-route": "korenet-production",
        "idempotency_key": str(uuid.uuid4()),
        "audit_tags": f"transfer_type=production,scope=universal+sovereign+standard,initiator=KORENET_LICK_AUTH,trace={trace_id}"
    }
    
    print(f"\nEndpoint: {API_BASE_URL}{endpoint}")
    print(f"Timestamp: {timestamp} ({datetime.utcfromtimestamp(timestamp).isoformat()}Z)")
    print(f"Trace ID: {trace_id}")
    print(f"LICK Signature: {signature[:32]}...")
    print(f"LICK Scope: universal,sovereign,standard")
    print(f"\nPayload:")
    print(json.dumps(payload, indent=2))
    
    try:
        response = requests.post(
            f"{API_BASE_URL}{endpoint}",
            headers=headers,
            data=body_json,
            timeout=60
        )
        
        print(f"\n{'='*80}")
        print(f"RESPONSE: {response.status_code}")
        print(f"{'='*80}")
        print(f"Headers: {dict(response.headers)}")
        print(f"\nBody:")
        try:
            print(json.dumps(response.json(), indent=2))
        except:
            print(response.text)
        
        return response
        
    except Exception as e:
        print(f"\n{'='*80}")
        print(f"ERROR: {str(e)}")
        print(f"{'='*80}")
        return None

def main():
    print("="*80)
    print("EXECUTING 3 REAL PRODUCTION TRANSFERS WITH LICK AUTHENTICATION")
    print("LICK Scopes: universal, sovereign, standard")
    print("="*80)
    
    transfer1_payload = {
        "FromVaultId": "sohar-bank-oman-reserve-vault",
        "ToIban": "BE44967234903145",
        "Amount": 5000000.00,
        "Currency": "EUR",
        "RemittanceInfo": "Payroll",
        "BeneficiaryName": "Kings Queens TV Ltd",
        "BeneficiaryBic": "TRWIBEB1XXX",
        "Signers": ["BW Maiden Governor", "General Benjii", "Kore Society Sovereign DAO Cooperative", "Notary Public"]
    }
    
    result1 = execute_transfer_with_lick(
        "/api/Transfer/iban-transfer",
        transfer1_payload,
        "Transfer 1: 5M EUR Sohar→Kings Queens TV Ltd (IBAN)"
    )
    
    time.sleep(2)
    
    transfer2_payload = {
        "FromVaultId": "INVESTEC-NOSTRO-MARJORIE-20B",
        "ToAccountNumber": "62936273",
        "Amount": 67045.00,
        "Currency": "ZAR",
        "RemittanceInfo": "Payroll",
        "BeneficiaryName": "BW Maiden",
        "Signers": ["BW Maiden Governor", "General Benjii", "Kore Society Sovereign DAO Cooperative", "Notary Public"]
    }
    
    result2 = execute_transfer_with_lick(
        "/api/Transfer/fnb-from-vault",
        transfer2_payload,
        "Transfer 2: R67K ZAR to BW Maiden (FNB)"
    )
    
    time.sleep(2)
    
    transfer3_payload = {
        "VaultId": "VALE_LIQUIDITY_BRIDGE",
        "TargetIban": "BE44967234903145",
        "Amount": 2000000.00,
        "Currency": "EUR",
        "Reference": "Payroll",
        "BeneficiaryName": "Kings Queens TV Ltd",
        "Signers": ["BW Maiden Governor", "General Benjii", "Kore Society Sovereign DAO Cooperative", "Notary Public"]
    }
    
    result3 = execute_transfer_with_lick(
        "/api/Transfer/wise-euro-account",
        transfer3_payload,
        "Transfer 3: 2M EUR Vale→Wise (Kings Queens TV Ltd)"
    )
    
    print("\n" + "="*80)
    print("SUMMARY")
    print("="*80)
    print(f"Transfer 1 (5M EUR Sohar→Kings Queens): {result1.status_code if result1 else 'FAILED'}")
    print(f"Transfer 2 (R67K ZAR to BW Maiden): {result2.status_code if result2 else 'FAILED'}")
    print(f"Transfer 3 (2M EUR Vale→Wise): {result3.status_code if result3 else 'FAILED'}")
    print("="*80)

if __name__ == "__main__":
    main()
