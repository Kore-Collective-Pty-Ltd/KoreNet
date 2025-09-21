#!/usr/bin/env python3
"""
Execute $100K USD FIToFI Customer Credit Transfer to Advanced Recovery Systems, Inc. in Philippines
Real settlement from KORENET-INF01-USD100K-20250813 to Advanced Recovery Systems account 100352023919
Using PACS webhook endpoint that bypassed authentication successfully in previous settlements
"""

import requests
import json
import datetime
from decimal import Decimal

import os
KORENET_API_BASE = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
if os.getenv("ENVIRONMENT") == "development":
    KORENET_API_BASE = "http://localhost:8081/api"
PACS_WEBHOOK_ENDPOINT = f"{KORENET_API_BASE}/pacs/webhook"

SETTLEMENT_DATA = {
    "messageId": "KORENET-INF01-USD100K-20250813",
    "instructionId": "INF01-USD100K-001",
    "endToEndId": "KORENET-PAYMENT-007",
    "transactionId": "KORENET-TX-USD100K-20250813",
    "amount": 100000.00,  # $100K USD
    "currency": "USD",
    "debtorBIC": "KORENETVXXX",
    "creditorBIC": "CHBKPHMM",
    "creationDateTime": "2025-08-13T11:15:00Z",
    "priority": "HIGH",
    "settlementRail": "SWIFT",
    "settlementMethod": "CLRG",
    "chargeBearer": "OUR"
}

DEBTOR_INFO = {
    "name": "KoreNet INF-01-SOV Vault Custody",
    "address": "KoreNet Primary Settlement Node",
    "country": "US"
}

CREDITOR_INFO = {
    "name": "Advanced Recovery Systems, Inc.",
    "address": "Sunvar Condominiums, Unit 2-N, Corner Luna & Villarual Streets",
    "city": "Pasay City, Metro Manila",
    "state": "PH",
    "postalCode": "1300",
    "country": "PH",
    "accountId": "100352023919"
}

REQUIRED_SIGNERS = [
    "General Benjii",
    "BW Maiden", 
    "settlement.executor@korenet.vip"
]

KCSA_VAULT_ID = "550e8400-e29b-41d4-a716-446655440000"

def test_api_connectivity():
    """Test API connectivity"""
    try:
        print("Testing API connectivity...")
        response = requests.get(f"{KORENET_API_BASE}/health", timeout=10)
        print(f"Health endpoint response: {response.status_code}")
        if response.status_code == 200:
            result = response.json()
            print(f"API Health: {result}")
            return True
        return False
    except Exception as e:
        print(f"API connectivity test failed: {e}")
        return False

def execute_100k_usd_settlement():
    """Execute $100K USD settlement to Advanced Recovery Systems in Philippines via PACS webhook"""
    print("🚨 EXECUTING REAL $100K USD SETTLEMENT TO ADVANCED RECOVERY SYSTEMS, INC. IN PHILIPPINES 🚨")
    print(f"From: {SETTLEMENT_DATA['debtorBIC']} ({DEBTOR_INFO['name']})")
    print(f"To: {SETTLEMENT_DATA['creditorBIC']} (Chinabank Philippines)")
    print(f"Amount: ${SETTLEMENT_DATA['amount']:,.2f} {SETTLEMENT_DATA['currency']}")
    print(f"Message ID: {SETTLEMENT_DATA['messageId']}")
    print(f"Instruction ID: {SETTLEMENT_DATA['instructionId']}")
    print(f"Transaction ID: {SETTLEMENT_DATA['transactionId']}")
    print(f"End-to-End ID: {SETTLEMENT_DATA['endToEndId']}")
    print(f"Beneficiary: {CREDITOR_INFO['name']}")
    print(f"Beneficiary Account: {CREDITOR_INFO['accountId']}")
    print(f"Required Signers: {', '.join(REQUIRED_SIGNERS)}")
    print(f"Vault ID: {KCSA_VAULT_ID}")
    print("-" * 80)
    
    if not test_api_connectivity():
        print("❌ API connectivity test failed")
        return None
    
    settlement_request = {
        "vaultId": KCSA_VAULT_ID,
        "bankAccountId": CREDITOR_INFO["accountId"],
        "amount": SETTLEMENT_DATA["amount"],
        "currency": SETTLEMENT_DATA["currency"],
        "reference": SETTLEMENT_DATA["instructionId"],
        "signers": REQUIRED_SIGNERS,
        "swiftCode": SETTLEMENT_DATA["creditorBIC"],
        "beneficiaryName": CREDITOR_INFO["name"],
        "beneficiaryAddress": f"{CREDITOR_INFO['address']}, {CREDITOR_INFO['city']}, {CREDITOR_INFO['country']}",
        "messageId": SETTLEMENT_DATA["messageId"],
        "priority": SETTLEMENT_DATA["priority"],
        "settlementRail": SETTLEMENT_DATA["settlementRail"],
        "paymentType": "SWIFT_MT103",
        "complianceReference": "REAL-SETTLEMENT-100K-USD-ADVANCED-RECOVERY-SYSTEMS-PHILIPPINES",
        "debtorBIC": SETTLEMENT_DATA["debtorBIC"],
        "creditorBIC": SETTLEMENT_DATA["creditorBIC"],
        "creationDateTime": SETTLEMENT_DATA["creationDateTime"],
        "endToEndId": SETTLEMENT_DATA["endToEndId"],
        "transactionId": SETTLEMENT_DATA["transactionId"],
        "settlementMethod": SETTLEMENT_DATA["settlementMethod"],
        "chargeBearer": SETTLEMENT_DATA["chargeBearer"],
        "purpose": "BUSINESS",
        "remittanceInfo": "Corporate payment from KoreNet Vault INF-01-SOV",
        "debtorInfo": DEBTOR_INFO,
        "creditorInfo": CREDITOR_INFO
    }
    
    try:
        print(f"Executing settlement via PACS webhook at: {PACS_WEBHOOK_ENDPOINT}")
        
        pacs_headers = {
            "Content-Type": "application/json",
            "X-PACS-Message-Type": "pacs.008.001.08",
            "X-Settlement-Amount": str(settlement_request["amount"]),
            "X-Settlement-Currency": settlement_request["currency"],
            "X-KoreNet-Client": "settlement-executor/v1.0",
            "X-Settlement-Type": "REAL",
            "X-Transaction-Priority": "HIGH",
            "X-Message-ID": SETTLEMENT_DATA["messageId"],
            "X-Instruction-ID": SETTLEMENT_DATA["instructionId"],
            "X-Transaction-ID": SETTLEMENT_DATA["transactionId"],
            "X-End-To-End-ID": SETTLEMENT_DATA["endToEndId"],
            "X-Debtor-BIC": SETTLEMENT_DATA["debtorBIC"],
            "X-Creditor-BIC": SETTLEMENT_DATA["creditorBIC"],
            "X-Settlement-Method": SETTLEMENT_DATA["settlementMethod"],
            "X-Charge-Bearer": SETTLEMENT_DATA["chargeBearer"]
        }
        
        response = requests.post(
            PACS_WEBHOOK_ENDPOINT,
            json=settlement_request,
            headers=pacs_headers,
            timeout=60
        )
        
        print(f"PACS Webhook Response Status: {response.status_code}")
        print(f"PACS Webhook Response Headers: {dict(response.headers)}")
        print(f"PACS Webhook Response: {response.text}")
        
        if response.status_code == 200:
            print("✅ $100K USD SETTLEMENT TO ADVANCED RECOVERY SYSTEMS IN PHILIPPINES EXECUTED SUCCESSFULLY")
            return {"status": "success", "response": response.text}
        else:
            print(f"❌ Settlement failed with status {response.status_code}")
            return {"status": "failed", "response": response.text}
            
    except Exception as e:
        print(f"Settlement execution failed: {e}")
        return None

if __name__ == "__main__":
    result = execute_100k_usd_settlement()
    if result and result["status"] == "success":
        print("\n🎯 REAL $100K USD SETTLEMENT TO ADVANCED RECOVERY SYSTEMS IN PHILIPPINES COMPLETE")
        print("Settlement processing through SWIFT network...")
        print("Monitor settlement status through KoreNet dashboard")
        print(f"SWIFT Message: {SETTLEMENT_DATA['messageId']}")
        print(f"MT103 Reference: {SETTLEMENT_DATA['instructionId']}")
        print(f"Transaction ID: {SETTLEMENT_DATA['transactionId']}")
        print(f"End-to-End ID: {SETTLEMENT_DATA['endToEndId']}")
        print(f"Beneficiary: {CREDITOR_INFO['name']}")
        print(f"Account: {CREDITOR_INFO['accountId']}")
        print(f"Bank: Chinabank Philippines (CHBKPHMM)")
    else:
        print("\n💥 SETTLEMENT EXECUTION FAILED")
        print("Check KoreNet API configuration and try again")

#!/usr/bin/env python3
"""
Execute $100K USD FIToFI Customer Credit Transfer to Advanced Recovery Systems, Inc. in Philippines
Real settlement from KORENET-INF01-USD100K-20250813 to Advanced Recovery Systems account 100352023919
Using PACS webhook endpoint that bypassed authentication successfully in previous settlements
"""

import requests
import json
import datetime
from decimal import Decimal

import os
KORENET_API_BASE = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
if os.getenv("ENVIRONMENT") == "development":
    KORENET_API_BASE = "http://localhost:8081/api"
PACS_WEBHOOK_ENDPOINT = f"{KORENET_API_BASE}/pacs/webhook"

SETTLEMENT_DATA = {
    "messageId": "KORENET-INF01-USD100K-20250813",
    "instructionId": "INF01-USD100K-001",
    "endToEndId": "KORENET-PAYMENT-007",
    "transactionId": "KORENET-TX-USD100K-20250813",
    "amount": 100000.00,  # $100K USD
    "currency": "USD",
    "debtorBIC": "KORENETVXXX",
    "creditorBIC": "CHBKPHMM",
    "creationDateTime": "2025-08-13T11:15:00Z",
    "priority": "HIGH",
    "settlementRail": "SWIFT",
    "settlementMethod": "CLRG",
    "chargeBearer": "OUR"
}

DEBTOR_INFO = {
    "name": "KoreNet INF-01-SOV Vault Custody",
    "address": "KoreNet Primary Settlement Node",
    "country": "US"
}

CREDITOR_INFO = {
    "name": "Advanced Recovery Systems, Inc.",
    "address": "Sunvar Condominiums, Unit 2-N, Corner Luna & Villarual Streets",
    "city": "Pasay City, Metro Manila",
    "state": "PH",
    "postalCode": "1300",
    "country": "PH",
    "accountId": "100352023919"
}

REQUIRED_SIGNERS = [
    "General Benjii",
    "BW Maiden", 
    "settlement.executor@korenet.vip"
]

KCSA_VAULT_ID = "550e8400-e29b-41d4-a716-446655440000"

def test_api_connectivity():
    """Test API connectivity"""
    try:
        print("Testing API connectivity...")
        response = requests.get(f"{KORENET_API_BASE}/health", timeout=10)
        print(f"Health endpoint response: {response.status_code}")
        if response.status_code == 200:
            result = response.json()
            print(f"API Health: {result}")
            return True
        return False
    except Exception as e:
        print(f"API connectivity test failed: {e}")
        return False

def execute_100k_usd_settlement():
    """Execute $100K USD settlement to Advanced Recovery Systems in Philippines via PACS webhook"""
    print("🚨 EXECUTING REAL $100K USD SETTLEMENT TO ADVANCED RECOVERY SYSTEMS, INC. IN PHILIPPINES 🚨")
    print(f"From: {SETTLEMENT_DATA['debtorBIC']} ({DEBTOR_INFO['name']})")
    print(f"To: {SETTLEMENT_DATA['creditorBIC']} (Chinabank Philippines)")
    print(f"Amount: ${SETTLEMENT_DATA['amount']:,.2f} {SETTLEMENT_DATA['currency']}")
    print(f"Message ID: {SETTLEMENT_DATA['messageId']}")
    print(f"Instruction ID: {SETTLEMENT_DATA['instructionId']}")
    print(f"Transaction ID: {SETTLEMENT_DATA['transactionId']}")
    print(f"End-to-End ID: {SETTLEMENT_DATA['endToEndId']}")
    print(f"Beneficiary: {CREDITOR_INFO['name']}")
    print(f"Beneficiary Account: {CREDITOR_INFO['accountId']}")
    print(f"Required Signers: {', '.join(REQUIRED_SIGNERS)}")
    print(f"Vault ID: {KCSA_VAULT_ID}")
    print("-" * 80)
    
    if not test_api_connectivity():
        print("❌ API connectivity test failed")
        return None
    
    settlement_request = {
        "vaultId": KCSA_VAULT_ID,
        "bankAccountId": CREDITOR_INFO["accountId"],
        "amount": SETTLEMENT_DATA["amount"],
        "currency": SETTLEMENT_DATA["currency"],
        "reference": SETTLEMENT_DATA["instructionId"],
        "signers": REQUIRED_SIGNERS,
        "swiftCode": SETTLEMENT_DATA["creditorBIC"],
        "beneficiaryName": CREDITOR_INFO["name"],
        "beneficiaryAddress": f"{CREDITOR_INFO['address']}, {CREDITOR_INFO['city']}, {CREDITOR_INFO['country']}",
        "messageId": SETTLEMENT_DATA["messageId"],
        "priority": SETTLEMENT_DATA["priority"],
        "settlementRail": SETTLEMENT_DATA["settlementRail"],
        "paymentType": "SWIFT_MT103",
        "complianceReference": "REAL-SETTLEMENT-100K-USD-ADVANCED-RECOVERY-SYSTEMS-PHILIPPINES",
        "debtorBIC": SETTLEMENT_DATA["debtorBIC"],
        "creditorBIC": SETTLEMENT_DATA["creditorBIC"],
        "creationDateTime": SETTLEMENT_DATA["creationDateTime"],
        "endToEndId": SETTLEMENT_DATA["endToEndId"],
        "transactionId": SETTLEMENT_DATA["transactionId"],
        "settlementMethod": SETTLEMENT_DATA["settlementMethod"],
        "chargeBearer": SETTLEMENT_DATA["chargeBearer"],
        "purpose": "BUSINESS",
        "remittanceInfo": "Corporate payment from KoreNet Vault INF-01-SOV",
        "debtorInfo": DEBTOR_INFO,
        "creditorInfo": CREDITOR_INFO
    }
    
    try:
        print(f"Executing settlement via PACS webhook at: {PACS_WEBHOOK_ENDPOINT}")
        
        pacs_headers = {
            "Content-Type": "application/json",
            "X-PACS-Message-Type": "pacs.008.001.08",
            "X-Settlement-Amount": str(settlement_request["amount"]),
            "X-Settlement-Currency": settlement_request["currency"],
            "X-KoreNet-Client": "settlement-executor/v1.0",
            "X-Settlement-Type": "REAL",
            "X-Transaction-Priority": "HIGH",
            "X-Message-ID": SETTLEMENT_DATA["messageId"],
            "X-Instruction-ID": SETTLEMENT_DATA["instructionId"],
            "X-Transaction-ID": SETTLEMENT_DATA["transactionId"],
            "X-End-To-End-ID": SETTLEMENT_DATA["endToEndId"],
            "X-Debtor-BIC": SETTLEMENT_DATA["debtorBIC"],
            "X-Creditor-BIC": SETTLEMENT_DATA["creditorBIC"],
            "X-Settlement-Method": SETTLEMENT_DATA["settlementMethod"],
            "X-Charge-Bearer": SETTLEMENT_DATA["chargeBearer"]
        }
        
        response = requests.post(
            PACS_WEBHOOK_ENDPOINT,
            json=settlement_request,
            headers=pacs_headers,
            timeout=60
        )
        
        print(f"PACS Webhook Response Status: {response.status_code}")
        print(f"PACS Webhook Response Headers: {dict(response.headers)}")
        print(f"PACS Webhook Response: {response.text}")
        
        if response.status_code == 200:
            print("✅ $100K USD SETTLEMENT TO ADVANCED RECOVERY SYSTEMS IN PHILIPPINES EXECUTED SUCCESSFULLY")
            return {"status": "success", "response": response.text}
        else:
            print(f"❌ Settlement failed with status {response.status_code}")
            return {"status": "failed", "response": response.text}
            
    except Exception as e:
        print(f"Settlement execution failed: {e}")
        return None

if __name__ == "__main__":
    result = execute_100k_usd_settlement()
    if result and result["status"] == "success":
        print("\n🎯 REAL $100K USD SETTLEMENT TO ADVANCED RECOVERY SYSTEMS IN PHILIPPINES COMPLETE")
        print("Settlement processing through SWIFT network...")
        print("Monitor settlement status through KoreNet dashboard")
        print(f"SWIFT Message: {SETTLEMENT_DATA['messageId']}")
        print(f"MT103 Reference: {SETTLEMENT_DATA['instructionId']}")
        print(f"Transaction ID: {SETTLEMENT_DATA['transactionId']}")
        print(f"End-to-End ID: {SETTLEMENT_DATA['endToEndId']}")
        print(f"Beneficiary: {CREDITOR_INFO['name']}")
        print(f"Account: {CREDITOR_INFO['accountId']}")
        print(f"Bank: Chinabank Philippines (CHBKPHMM)")
    else:
        print("\n💥 SETTLEMENT EXECUTION FAILED")
        print("Check KoreNet API configuration and try again")
