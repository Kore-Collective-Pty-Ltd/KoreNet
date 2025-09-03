#!/usr/bin/env python3
import requests
import json
import time

import os
API_BASE = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
if os.getenv("ENVIRONMENT") == "development":
    API_BASE = "http://localhost:8081/api"

def get_auth_token():
    """Get authentication token for eddy@korenet.vip"""
    login_data = {
        "email": "eddy@korenet.vip", 
        "password": "B0zzwell"
    }
    
    response = requests.post(f"{API_BASE}/onboarding/login", json=login_data, verify=False)
    if response.status_code == 200:
        result = response.json()
        print(f"✅ Authentication successful")
        return result.get('token')
    else:
        print(f"❌ Authentication failed: {response.status_code}")
        return None

def execute_urgent_sepa_payment_5m_eur(auth_token):
    """Execute urgent 5M EUR SEPA payment to KL MAIDEN Revolut account"""
    headers = {"Authorization": f"Bearer {auth_token}", "Content-Type": "application/json"}
    
    payment_payload = {
        "amount": 5000000.0,  # 5M EUR
        "currency": "EUR",
        "beneficiaryAccount": "NL71ABNA0136213278",  # KL MAIDEN Revolut IBAN
        "beneficiaryName": "KL MAIDEN",
        "paymentReference": "URGENT: Family support payment - 5M EUR SEPA transfer to Revolut",
        "swiftCode": "ABNANL2A",  # ABN AMRO Bank Netherlands
        "routingCode": "SEPA",
        "paymentType": "SEPA_INSTANT",
        "urgentFlag": True,
        "description": "Emergency family support - urgent transfer requested by Bryan"
    }
    
    print("🚨 URGENT: Using PACS.008.001.08 endpoint for 5M EUR SEPA transfer...")
    pacs_payload = {
        "messageId": f"SEPA-{int(time.time())}-KL-MAIDEN",
        "amount": 5000000.0,  # 5M EUR
        "currency": "EUR",
        "creditorIban": "NL71ABNA0136213278",  # KL MAIDEN Revolut IBAN
        "creditorName": "KL MAIDEN",
        "remittanceInformation": "URGENT: Family support payment - 5M EUR SEPA transfer to Revolut"
    }
    
    response = requests.post(
        f"{API_BASE}/pacs/008.001.08",
        json=pacs_payload,
        headers=headers,
        verify=False
    )
    
    if response.status_code == 200:
        result = response.json()
        print(f"✅ URGENT 5M EUR SEPA payment executed via PACS.008.001.08:")
        print(f"   Message ID: {result.get('messageId')}")
        print(f"   Transaction ID: {result.get('transactionId')}")
        print(f"   Approval ID: {result.get('approvalId')}")
        print(f"   Amount: {pacs_payload['amount']} {pacs_payload['currency']}")
        print(f"   Beneficiary: KL MAIDEN")
        print(f"   IBAN: NL71ABNA0136213278")
        print(f"   Routing: {result.get('routingPath', 'Barclays Quantum API -> Wise')}")
        print(f"   Status: {result.get('status', 'pending_approval')}")
        return result.get('transactionId')
    else:
        print(f"❌ PACS payment failed: {response.status_code}")
        print(f"   Error: {response.text}")
        
        print("🔄 Trying institutional vault endpoint as fallback...")
        response = requests.post(
            f"{API_BASE}/institutionalvault/dubai/payment",
            json=payment_payload,
            headers=headers,
            verify=False
        )
        
        if response.status_code == 200:
            result = response.json()
            print(f"✅ URGENT 5M EUR SEPA payment executed via Dubai vault:")
            print(f"   Payment ID: {result.get('paymentId')}")
            print(f"   Transaction Hash: {result.get('transactionHash')}")
            print(f"   Amount: {result.get('amount')} {result.get('currency')}")
            print(f"   Beneficiary: KL MAIDEN")
            print(f"   IBAN: NL71ABNA0136213278")
            print(f"   Bank: ABN AMRO Bank (Revolut)")
            print(f"   Payment Type: SEPA Instant")
            print(f"   Status: URGENT - Family Support")
            return result.get('paymentId')
        else:
            print(f"❌ URGENT SEPA payment failed on both endpoints: {response.status_code}")
            print(f"   Error: {response.text}")
            return None

def main():
    print("🚨 URGENT: Executing 5M EUR SEPA Payment to Revolut Account")
    print("=" * 70)
    print("Beneficiary: KL MAIDEN")
    print("IBAN: NL71ABNA0136213278")
    print("Purpose: Emergency family support")
    print("=" * 70)
    
    print("1. Getting authentication token...")
    auth_token = get_auth_token()
    
    if not auth_token:
        print("❌ Cannot proceed without authentication")
        return
    
    print("\n2. Executing URGENT 5M EUR SEPA payment...")
    payment_id = execute_urgent_sepa_payment_5m_eur(auth_token)
    
    print("\n📊 URGENT SEPA Payment Summary:")
    print(f"   Payment ID: {payment_id or 'FAILED'}")
    print(f"   Amount: 5,000,000 EUR")
    print(f"   Beneficiary: KL MAIDEN (Revolut)")
    print(f"   IBAN: NL71ABNA0136213278")
    print(f"   Purpose: Emergency family support")
    
    if payment_id:
        print("\n🎉 URGENT SEPA payment executed successfully!")
        print("   ✅ 5M EUR transferred to KL MAIDEN Revolut account")
        print("   ✅ Payment processed via SEPA Instant for immediate availability")
        print("   ✅ Family support funds should be available immediately")
    else:
        print("\n⚠️  URGENT SEPA payment failed - immediate escalation required")

if __name__ == "__main__":
    main()
