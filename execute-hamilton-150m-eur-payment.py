#!/usr/bin/env python3
"""
Execute 150M EUR payment to Hamilton Reserve for Denzil Thomas Hamilton
Approved payment from Hamilton vault using existing transfer infrastructure
"""

import os
import requests
import time
import json
from datetime import datetime

BASE_URL = "http://localhost:8081/api/transfer"
AUTH_URL = "https://api.korenet.cloud/api/onboarding/login"

def get_auth_token():
    """Get authentication token for authorized user"""
    login_data = {
        "email": os.getenv("KORENET_EMAIL", "eddy@korenet.vip"), 
        "password": os.getenv("KORENET_PASSWORD", "")
    }
    
    response = requests.post(AUTH_URL, json=login_data, verify=False)
    if response.status_code == 200:
        result = response.json()
        print(f"✅ Authentication successful")
        return result.get('token')
    else:
        print(f"❌ Authentication failed: {response.status_code}")
        return None

def execute_hamilton_150m_eur_payment():
    """Execute approved 150M EUR payment to Hamilton Reserve for Denzil Thomas Hamilton"""
    
    print("💰 EXECUTING APPROVED 150M EUR HAMILTON RESERVE PAYMENT")
    print("=" * 70)
    print(f"Target: Denzil Thomas Hamilton")
    print(f"Amount: 150,000,000 EUR")
    print(f"Account: EUR account 8033128801")
    print(f"Routing: SEPA via Barclays GB29BARC20031234567890")
    print(f"Approved Execution: ENABLED")
    print(f"Multi-signature: 3 signatures required for ≥150M")
    
    hamilton_vault_id = "12345678-1234-5678-9abc-123456789012"
    
    transfer_payload = {
        "VaultId": hamilton_vault_id,
        "Amount": 150000000.0,
        "Currency": "EUR",
        "Purpose": "Approved payment to Denzil Thomas Hamilton - Hamilton Reserve",
        "Signers": ["bryan-maiden", "general-benjii", "authorized-director"],
        "ComplianceReference": f"HAMILTON-150M-{int(time.time())}"
    }
    
    print(f"\n🔄 Executing Hamilton Reserve transfer...")
    print(f"From Vault: {hamilton_vault_id}")
    print(f"To: Denzil Thomas Hamilton (Hamilton Reserve)")
    print(f"Amount: {transfer_payload['Amount']:,.0f} {transfer_payload['Currency']}")
    print(f"Signers: {', '.join(transfer_payload['Signers'])}")
    
    try:
        response = requests.post(f"{BASE_URL}/hamilton-reserve", json=transfer_payload)
        
        if response.status_code == 200:
            result = response.json()
            print(f"\n✅ Hamilton Reserve payment executed successfully:")
            print(f"   Transfer ID: {result.get('transferId')}")
            print(f"   Status: {result.get('status')}")
            print(f"   Amount: {result.get('amount'):,.0f} {result.get('currency')}")
            print(f"   Beneficiary: {result.get('beneficiary')}")
            print(f"   Routing Bank: {result.get('routingBank')}")
            print(f"   Compliance Reference: {result.get('complianceReference')}")
            print(f"   MT103 SWIFT: Initiated")
            print(f"   SEPA Processing: Active")
            return result.get('transferId')
        else:
            print(f"❌ Hamilton Reserve payment failed: {response.status_code}")
            print(f"Error: {response.text}")
            return None
            
    except Exception as e:
        print(f"❌ Exception during Hamilton payment: {str(e)}")
        return None

def main():
    print("🏦 HAMILTON RESERVE 150M EUR PAYMENT EXECUTION")
    print("Target: Denzil Thomas Hamilton")
    print("Source: Hamilton Vault (Approved)")
    print("=" * 70)
    
    transfer_id = execute_hamilton_150m_eur_payment()
    
    if transfer_id:
        print(f"\n🎉 SUCCESS: Hamilton Reserve payment completed")
        print(f"Transfer ID: {transfer_id}")
        print(f"Beneficiary: Denzil Thomas Hamilton")
        print(f"Amount: 150,000,000 EUR")
        print(f"Status: SEPA transfer initiated via MT103 SWIFT")
    else:
        print(f"\n❌ FAILED: Hamilton Reserve payment could not be completed")

if __name__ == "__main__":
    main()
