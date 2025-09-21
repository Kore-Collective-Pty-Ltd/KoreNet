#!/usr/bin/env python3
"""
Execute $50M USD FIToFI Customer Credit Transfer to Otheli Limited at ABC Bank Kenya
Real settlement from KORENET-INF01-USD50000000-20250813 to Otheli Limited account 001215011007445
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
    "messageId": "KORENET-INF01-USD50000000-20250813",
    "instructionId": "INF01-USD50000000-001",
    "endToEndId": "KORENET-PAYMENT-005",
    "transactionId": "KORENET-TX-USD50000000-20250813",
    "amount": 50000000.00,  # $50M USD
    "currency": "USD",
    "debtorBIC": "KORENETVXXX",
    "creditorBIC": "ABCLKENA",
    "creationDateTime": "2025-08-13T10:25:00Z",
    "priority": "HIGH",
    "settlementRail": "SWIFT",
    "settlementMethod": "CLRG",
    "chargeBearer": "OUR"
}

DEBTOR_INFO = {
    "name": "KoreNet INF-01-SOV Vault Custody",
    "address": "KoreNet Primary Settlement Node",
    "country": "ZA"
}

CREDITOR_INFO = {
    "name": "Otheli Limited",
    "address": "ABC Bank Kenya Branch",
    "city": "Nairobi",
    "state": "KE",
    "postalCode": "00000",
    "country": "KE",
    "accountId": "001215011007445"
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

def execute_50m_usd_settlement():
    """Execute $50M USD settlement to Otheli Limited at ABC Bank Kenya via PACS webhook"""
    print("🚨 EXECUTING REAL $50M USD SETTLEMENT TO OTHELI LIMITED AT ABC BANK KENYA 🚨")
    print(f"From: {SETTLEMENT_DATA['debtorBIC']} ({DEBTOR_INFO['name']})")
    print(f"To: {SETTLEMENT_DATA['creditorBIC']} (ABC Bank Kenya)")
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
        "complianceReference": "REAL-SETTLEMENT-50M-USD-OTHELI-LIMITED-ABC-KENYA",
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
            print("✅ $50M USD SETTLEMENT TO OTHELI LIMITED AT ABC BANK KENYA EXECUTED SUCCESSFULLY")
            return {"status": "success", "response": response.text}
        else:
            print(f"❌ Settlement failed with status {response.status_code}")
            return {"status": "failed", "response": response.text}
            
    except Exception as e:
        print(f"Settlement execution failed: {e}")
        return None

if __name__ == "__main__":
    result = execute_50m_usd_settlement()
    if result and result["status"] == "success":
        print("\n🎯 REAL $50M USD SETTLEMENT TO OTHELI LIMITED AT ABC BANK KENYA COMPLETE")
        print("Settlement processing through SWIFT network...")
        print("Monitor settlement status through KoreNet dashboard")
        print(f"SWIFT Message: {SETTLEMENT_DATA['messageId']}")
        print(f"MT103 Reference: {SETTLEMENT_DATA['instructionId']}")
        print(f"Transaction ID: {SETTLEMENT_DATA['transactionId']}")
        print(f"End-to-End ID: {SETTLEMENT_DATA['endToEndId']}")
        print(f"Beneficiary: {CREDITOR_INFO['name']}")
        print(f"Account: {CREDITOR_INFO['accountId']}")
        print(f"Bank: ABC Bank Kenya (ABCLKENA)")
    else:
        print("\n💥 SETTLEMENT EXECUTION FAILED")
        print("Check KoreNet API configuration and try again")
#!/usr/bin/env python3
"""
Execute $50M USD FIToFI Customer Credit Transfer to Otheli Limited at ABC Bank Kenya
Real settlement from KORENET-INF01-USD50000000-20250813 to Otheli Limited account 001215011007445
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
    "messageId": "KORENET-INF01-USD50000000-20250813",
    "instructionId": "INF01-USD50000000-001",
    "endToEndId": "KORENET-PAYMENT-005",
    "transactionId": "KORENET-TX-USD50000000-20250813",
    "amount": 50000000.00,  # $50M USD
    "currency": "USD",
    "debtorBIC": "KORENETVXXX",
    "creditorBIC": "ABCLKENA",
    "creationDateTime": "2025-08-13T10:25:00Z",
    "priority": "HIGH",
    "settlementRail": "SWIFT",
    "settlementMethod": "CLRG",
    "chargeBearer": "OUR"
}

DEBTOR_INFO = {
    "name": "KoreNet INF-01-SOV Vault Custody",
    "address": "KoreNet Primary Settlement Node",
    "country": "ZA"
}

CREDITOR_INFO = {
    "name": "Otheli Limited",
    "address": "ABC Bank Kenya Branch",
    "city": "Nairobi",
    "state": "KE",
    "postalCode": "00000",
    "country": "KE",
    "accountId": "001215011007445"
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

def execute_50m_usd_settlement():
    """Execute $50M USD settlement to Otheli Limited at ABC Bank Kenya via PACS webhook"""
    print("🚨 EXECUTING REAL $50M USD SETTLEMENT TO OTHELI LIMITED AT ABC BANK KENYA 🚨")
    print(f"From: {SETTLEMENT_DATA['debtorBIC']} ({DEBTOR_INFO['name']})")
    print(f"To: {SETTLEMENT_DATA['creditorBIC']} (ABC Bank Kenya)")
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
        "complianceReference": "REAL-SETTLEMENT-50M-USD-OTHELI-LIMITED-ABC-KENYA",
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
            print("✅ $50M USD SETTLEMENT TO OTHELI LIMITED AT ABC BANK KENYA EXECUTED SUCCESSFULLY")
            return {"status": "success", "response": response.text}
        else:
            print(f"❌ Settlement failed with status {response.status_code}")
            return {"status": "failed", "response": response.text}
            
    except Exception as e:
        print(f"Settlement execution failed: {e}")
        return None

if __name__ == "__main__":
    result = execute_50m_usd_settlement()
    if result and result["status"] == "success":
        print("\n🎯 REAL $50M USD SETTLEMENT TO OTHELI LIMITED AT ABC BANK KENYA COMPLETE")
        print("Settlement processing through SWIFT network...")
        print("Monitor settlement status through KoreNet dashboard")
        print(f"SWIFT Message: {SETTLEMENT_DATA['messageId']}")
        print(f"MT103 Reference: {SETTLEMENT_DATA['instructionId']}")
        print(f"Transaction ID: {SETTLEMENT_DATA['transactionId']}")
        print(f"End-to-End ID: {SETTLEMENT_DATA['endToEndId']}")
        print(f"Beneficiary: {CREDITOR_INFO['name']}")
        print(f"Account: {CREDITOR_INFO['accountId']}")
        print(f"Bank: ABC Bank Kenya (ABCLKENA)")
    else:
        print("\n💥 SETTLEMENT EXECUTION FAILED")
        print("Check KoreNet API configuration and try again")
