#!/usr/bin/env python3
import requests
import json
from datetime import datetime

API_URL = "https://api.korenet.cloud/api/escrow/settlement/initiate"

request_data = {
    "amount": 2000000000.00,
    "currency": "USD",
    "purpose": "Escrow settlement — client funds deposit, visible & spendable on posting",
    "valueDate": datetime.utcnow().strftime("%Y-%m-%d"),
    "beneficiary": {
        "accountName": "Hire One Vet",
        "accountNumber": "701988997",
        "routingNumber": "111000614",
        "bankName": "Chase Bank",
        "swiftCode": "CHASUS33",
        "contact": {"name": "Bob", "email": "Beringer", "phone": "+12404756858"}
    },
    "escrowContract": {
        "platform": "KoreNet Escrow Framework",
        "environment": "production",
        "contractType": "Multisig Escrow (on-chain anchor + off-chain bank settlement)",
        "currencyHandling": "fiat-rail (USD) with on-chain USD stablecoin mirror / proof-of-funds",
        "settlementPolicy": {
            "requestedSettlement": "T+0",
            "finality": "subject to beneficiary bank credit and treasury confirmation"
        },
        "multisig": {
            "requiredSigners": 2,
            "signerRoles": ["Treasury_Signer", "Legal_Signer"]
        },
        "releaseConditions": [
            "bank_credit_confirmation_received",
            "treasury_release_approved",
            "client_portal_visibility_flag_set"
        ],
        "disputeWindowHours": 24,
        "auditTrailEnabled": True
    },
    "preExecutionChecks": {
        "kycDocId": "KYC-HIRE-ONE-VET-20251030",
        "sanctionsScreeningResult": "CLEARED-20251030-001",
        "sourceOfFundsDocId": "SOF-KORENET-TREASURY-20251030",
        "treasuryBalanceProofId": "TREASURY-BALANCE-2B-USD-20251030",
        "boardApprovalDocId": "BOARD-APPROVAL-2B-ESCROW-20251030",
        "correspondentBankConfirmed": True,
        "swiftUetrEnabled": True
    },
    "requestorEmail": "bryan@korenet.cloud",
    "environment": "production",
    "priority": "Critical"
}

print("=" * 80)
print("EXECUTING $2B USD ESCROW SETTLEMENT TO HIRE ONE VET")
print("=" * 80)
print(f"URL: {API_URL}")
print(f"Amount: ${request_data['amount']:,.2f} {request_data['currency']}")
print(f"Beneficiary: {request_data['beneficiary']['accountName']}")
print(f"Bank: {request_data['beneficiary']['bankName']}")
print(f"Account: {request_data['beneficiary']['accountNumber']}")
print(f"Routing: {request_data['beneficiary']['routingNumber']}")
print("=" * 80)
print()

try:
    response = requests.post(
        API_URL,
        json=request_data,
        headers={"Content-Type": "application/json"},
        verify=False,
        timeout=120
    )
    
    print(f"Status Code: {response.status_code}")
    print()
    
    if response.status_code == 200:
        result = response.json()
        print("=" * 80)
        print("✓ ESCROW SETTLEMENT SUCCESSFULLY EXECUTED")
        print("=" * 80)
        print(json.dumps(result, indent=2))
        print()
        print("=" * 80)
        print("TRANSACTION DETAILS")
        print("=" * 80)
        if "escrowAddress" in result:
            print(f"Escrow ID: {result.get('escrowAddress', 'N/A')}")
        if "uetr" in result:
            print(f"UETR: {result.get('uetr', 'N/A')}")
        if "bankInstructionReference" in result:
            print(f"Bank Instruction Reference: {result.get('bankInstructionReference', 'N/A')}")
        if "finalStatus" in result:
            print(f"Status: {result.get('finalStatus', 'N/A')}")
        print("=" * 80)
    else:
        print("=" * 80)
        print("✗ ESCROW SETTLEMENT FAILED")
        print("=" * 80)
        print(f"Status Code: {response.status_code}")
        print(f"Response: {response.text}")
        print("=" * 80)
        
except Exception as e:
    print(f"✗ Error: {e}")
    import traceback
    traceback.print_exc()
