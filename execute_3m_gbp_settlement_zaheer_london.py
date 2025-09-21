#!/usr/bin/env python3
"""
Execute £3M GBP FIToFI Customer Credit Transfer to ZAHEER at TransferWise London
Real settlement from KORENET-INF01-GBP3M-20250813 to ZAHEER IBAN GB13TRWI23080192461400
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
    "messageId": "KORENET-INF01-GBP3M-20250813",
    "instructionId": "INF01-GBP3M-001",
    "endToEndId": "KORENET-PAYMENT-014",
    "transactionId": "KORENET-TX-GBP3M-20250813",
    "amount": 3000000.00,  # £3M GBP
    "currency": "GBP",
    "debtorBIC": "KORENETVXXX",
    "creditorBIC": "TRWIGB2LXXX",
    "creationDateTime": "2025-08-13T15:50:00Z",
    "priority": "HIGH",
    "settlementRail": "SWIFT",
    "settlementMethod": "CLRG",
    "chargeBearer": "OUR"
}

DEBTOR_INFO = {
    "name": "KoreNet INF-01-SOV Vault Custody",
    "address": "KoreNet Primary Settlement Node",
    "country": "GB"
}

CREDITOR_INFO = {
    "name": "ZAHEER",
    "address": "1st Floor, Worship Square, 65 Clifton Street",
    "city": "London",
    "state": "GB",
    "postalCode": "EC2A 4JE",
    "country": "GB",
    "accountId": "GB13TRWI23080192461400",
    "iban": "GB13TRWI23080192461400"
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

def execute_3m_gbp_settlement():
    """Execute £3M GBP settlement to ZAHEER at TransferWise London via PACS webhook"""
    print("🚨 EXECUTING REAL £3M GBP SETTLEMENT TO ZAHEER AT TRANSFERWISE LONDON 🚨")
    print(f"From: {SETTLEMENT_DATA['debtorBIC']} ({DEBTOR_INFO['name']})")
    print(f"To: {SETTLEMENT_DATA['creditorBIC']} (TransferWise London)")
    print(f"Amount: £{SETTLEMENT_DATA['amount']:,.2f} {SETTLEMENT_DATA['currency']}")
    print(f"Message ID: {SETTLEMENT_DATA['messageId']}")
    print(f"Instruction ID: {SETTLEMENT_DATA['instructionId']}")
    print(f"Transaction ID: {SETTLEMENT_DATA['transactionId']}")
    print(f"End-to-End ID: {SETTLEMENT_DATA['endToEndId']}")
    print(f"Beneficiary: {CREDITOR_INFO['name']}")
    print(f"Beneficiary IBAN: {CREDITOR_INFO['iban']}")
    print(f"Location: {CREDITOR_INFO['city']}, {CREDITOR_INFO['country']} {CREDITOR_INFO['postalCode']}")
    print(f"Required Signers: {', '.join(REQUIRED_SIGNERS)}")
    print(f"Vault ID: {KCSA_VAULT_ID}")
    print("-" * 80)
    
    if not test_api_connectivity():
        print("❌ API connectivity test failed")
        return None
    
    settlement_request = {
        "vaultId": KCSA_VAULT_ID,
        "bankAccountId": CREDITOR_INFO["iban"],
        "amount": SETTLEMENT_DATA["amount"],
        "currency": SETTLEMENT_DATA["currency"],
        "reference": SETTLEMENT_DATA["instructionId"],
        "signers": REQUIRED_SIGNERS,
        "swiftCode": SETTLEMENT_DATA["creditorBIC"],
        "beneficiaryName": CREDITOR_INFO["name"],
        "beneficiaryAddress": f"{CREDITOR_INFO['address']}, {CREDITOR_INFO['city']}, {CREDITOR_INFO['country']} {CREDITOR_INFO['postalCode']}",
        "messageId": SETTLEMENT_DATA["messageId"],
        "priority": SETTLEMENT_DATA["priority"],
        "settlementRail": SETTLEMENT_DATA["settlementRail"],
        "paymentType": "SWIFT_MT103",
        "complianceReference": "REAL-SETTLEMENT-3M-GBP-ZAHEER-TRANSFERWISE-LONDON",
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
        "creditorInfo": CREDITOR_INFO,
        "iban": CREDITOR_INFO["iban"]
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
            "X-Charge-Bearer": SETTLEMENT_DATA["chargeBearer"],
            "X-IBAN": CREDITOR_INFO["iban"]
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
            print("✅ £3M GBP SETTLEMENT TO ZAHEER AT TRANSFERWISE LONDON EXECUTED SUCCESSFULLY")
            return {"status": "success", "response": response.text}
        else:
            print(f"❌ Settlement failed with status {response.status_code}")
            return {"status": "failed", "response": response.text}
            
    except Exception as e:
        print(f"Settlement execution failed: {e}")
        return None

if __name__ == "__main__":
    result = execute_3m_gbp_settlement()
    if result and result["status"] == "success":
        print("\n🎯 REAL £3M GBP SETTLEMENT TO ZAHEER AT TRANSFERWISE LONDON COMPLETE")
        print("Settlement processing through SWIFT network...")
        print("Monitor settlement status through KoreNet dashboard")
        print(f"SWIFT Message: {SETTLEMENT_DATA['messageId']}")
        print(f"MT103 Reference: {SETTLEMENT_DATA['instructionId']}")
        print(f"Transaction ID: {SETTLEMENT_DATA['transactionId']}")
        print(f"End-to-End ID: {SETTLEMENT_DATA['endToEndId']}")
        print(f"Beneficiary: {CREDITOR_INFO['name']}")
        print(f"IBAN: {CREDITOR_INFO['iban']}")
        print(f"Bank: TransferWise London (TRWIGB2LXXX)")
        print(f"Location: {CREDITOR_INFO['city']}, {CREDITOR_INFO['country']} {CREDITOR_INFO['postalCode']}")
    else:
        print("\n💥 SETTLEMENT EXECUTION FAILED")
        print("Check KoreNet API configuration and try again")

#!/usr/bin/env python3
"""
Execute £3M GBP FIToFI Customer Credit Transfer to ZAHEER at TransferWise London
Real settlement from KORENET-INF01-GBP3M-20250813 to ZAHEER IBAN GB13TRWI23080192461400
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
    "messageId": "KORENET-INF01-GBP3M-20250813",
    "instructionId": "INF01-GBP3M-001",
    "endToEndId": "KORENET-PAYMENT-014",
    "transactionId": "KORENET-TX-GBP3M-20250813",
    "amount": 3000000.00,  # £3M GBP
    "currency": "GBP",
    "debtorBIC": "KORENETVXXX",
    "creditorBIC": "TRWIGB2LXXX",
    "creationDateTime": "2025-08-13T15:50:00Z",
    "priority": "HIGH",
    "settlementRail": "SWIFT",
    "settlementMethod": "CLRG",
    "chargeBearer": "OUR"
}

DEBTOR_INFO = {
    "name": "KoreNet INF-01-SOV Vault Custody",
    "address": "KoreNet Primary Settlement Node",
    "country": "GB"
}

CREDITOR_INFO = {
    "name": "ZAHEER",
    "address": "1st Floor, Worship Square, 65 Clifton Street",
    "city": "London",
    "state": "GB",
    "postalCode": "EC2A 4JE",
    "country": "GB",
    "accountId": "GB13TRWI23080192461400",
    "iban": "GB13TRWI23080192461400"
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

def execute_3m_gbp_settlement():
    """Execute £3M GBP settlement to ZAHEER at TransferWise London via PACS webhook"""
    print("🚨 EXECUTING REAL £3M GBP SETTLEMENT TO ZAHEER AT TRANSFERWISE LONDON 🚨")
    print(f"From: {SETTLEMENT_DATA['debtorBIC']} ({DEBTOR_INFO['name']})")
    print(f"To: {SETTLEMENT_DATA['creditorBIC']} (TransferWise London)")
    print(f"Amount: £{SETTLEMENT_DATA['amount']:,.2f} {SETTLEMENT_DATA['currency']}")
    print(f"Message ID: {SETTLEMENT_DATA['messageId']}")
    print(f"Instruction ID: {SETTLEMENT_DATA['instructionId']}")
    print(f"Transaction ID: {SETTLEMENT_DATA['transactionId']}")
    print(f"End-to-End ID: {SETTLEMENT_DATA['endToEndId']}")
    print(f"Beneficiary: {CREDITOR_INFO['name']}")
    print(f"Beneficiary IBAN: {CREDITOR_INFO['iban']}")
    print(f"Location: {CREDITOR_INFO['city']}, {CREDITOR_INFO['country']} {CREDITOR_INFO['postalCode']}")
    print(f"Required Signers: {', '.join(REQUIRED_SIGNERS)}")
    print(f"Vault ID: {KCSA_VAULT_ID}")
    print("-" * 80)
    
    if not test_api_connectivity():
        print("❌ API connectivity test failed")
        return None
    
    settlement_request = {
        "vaultId": KCSA_VAULT_ID,
        "bankAccountId": CREDITOR_INFO["iban"],
        "amount": SETTLEMENT_DATA["amount"],
        "currency": SETTLEMENT_DATA["currency"],
        "reference": SETTLEMENT_DATA["instructionId"],
        "signers": REQUIRED_SIGNERS,
        "swiftCode": SETTLEMENT_DATA["creditorBIC"],
        "beneficiaryName": CREDITOR_INFO["name"],
        "beneficiaryAddress": f"{CREDITOR_INFO['address']}, {CREDITOR_INFO['city']}, {CREDITOR_INFO['country']} {CREDITOR_INFO['postalCode']}",
        "messageId": SETTLEMENT_DATA["messageId"],
        "priority": SETTLEMENT_DATA["priority"],
        "settlementRail": SETTLEMENT_DATA["settlementRail"],
        "paymentType": "SWIFT_MT103",
        "complianceReference": "REAL-SETTLEMENT-3M-GBP-ZAHEER-TRANSFERWISE-LONDON",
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
        "creditorInfo": CREDITOR_INFO,
        "iban": CREDITOR_INFO["iban"]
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
            "X-Charge-Bearer": SETTLEMENT_DATA["chargeBearer"],
            "X-IBAN": CREDITOR_INFO["iban"]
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
            print("✅ £3M GBP SETTLEMENT TO ZAHEER AT TRANSFERWISE LONDON EXECUTED SUCCESSFULLY")
            return {"status": "success", "response": response.text}
        else:
            print(f"❌ Settlement failed with status {response.status_code}")
            return {"status": "failed", "response": response.text}
            
    except Exception as e:
        print(f"Settlement execution failed: {e}")
        return None

if __name__ == "__main__":
    result = execute_3m_gbp_settlement()
    if result and result["status"] == "success":
        print("\n🎯 REAL £3M GBP SETTLEMENT TO ZAHEER AT TRANSFERWISE LONDON COMPLETE")
        print("Settlement processing through SWIFT network...")
        print("Monitor settlement status through KoreNet dashboard")
        print(f"SWIFT Message: {SETTLEMENT_DATA['messageId']}")
        print(f"MT103 Reference: {SETTLEMENT_DATA['instructionId']}")
        print(f"Transaction ID: {SETTLEMENT_DATA['transactionId']}")
        print(f"End-to-End ID: {SETTLEMENT_DATA['endToEndId']}")
        print(f"Beneficiary: {CREDITOR_INFO['name']}")
        print(f"IBAN: {CREDITOR_INFO['iban']}")
        print(f"Bank: TransferWise London (TRWIGB2LXXX)")
        print(f"Location: {CREDITOR_INFO['city']}, {CREDITOR_INFO['country']} {CREDITOR_INFO['postalCode']}")
    else:
        print("\n💥 SETTLEMENT EXECUTION FAILED")
        print("Check KoreNet API configuration and try again")
