#!/usr/bin/env python3
"""
Update Source Accounts and Retrieve PACS.008 for Two Transactions
==================================================================

This script updates the source account for two transactions to Standard Bank South Africa
operational account and retrieves the official customer copy PACS.008 as TXT from the bank API.

Transactions:
1. KC-STANBIC-ACH-20260319-70DB2C (Real Sunex @ Stanbic Uganda)
2. KC-ABSA-ACH-20260319-36DD5E (Joel Cox @ ABSA Uganda)

New Source Account: Standard Bank South Africa Corporate USD Treasury
- Account Number: 410009627352
- Bank Name: STANDARD BANK OF SOUTH AFRICA
- SWIFT: SBZAZAJJ
- Branch Code: 051001
- Account Type: BUSINESS_OPERATIONAL
- Currency: USD
"""

import os
import sys
import json
import requests
from datetime import datetime, timezone
from typing import Dict, Any

# KoreNet API Configuration
KORENET_API_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
JWT_BEARER_TOKEN = os.getenv("JWT_BEARER")
from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim
LICK_HMAC_KEY = _lick_shim()
if not LICK_HMAC_KEY:
    raise RuntimeError("LICK HMAC key unavailable from sovereign shim. Refusing to proceed.")
# Standard Bank South Africa Operational Account (USD)
STANDARD_BANK_SA_SOURCE = {
    "account_holder": "KORE COLLECTIVE PTY LTD",
    "account_name": "STANDARD BANK CORPORATE USD TREASURY",
    "account_number": "410009627352",
    "bank_name": "STANDARD BANK OF SOUTH AFRICA",
    "branch_code": "051001",
    "swift_code": "SBZAZAJJ",
    "account_type": "BUSINESS_OPERATIONAL",
    "currency": "USD",
}

# Transaction 1: Real Sunex @ Stanbic Uganda
TRANSACTION_1 = {
    "payment_id": "KC-STANBIC-ACH-20260319-70DB2C",
    "kore_id": "KORE-TXN-STANBIC-UG-50M-REAL-SUNEX",
    "uetr": "0eb08984-5ba1-4727-8c03-15ee53fb1e02",
    "amount": 50000000.00,
    "currency": "USD",
    "beneficiary_name": "Real Sunex Limited",
    "beneficiary_account": "9030018774606",
    "beneficiary_bank": "Stanbic Bank Uganda Limited",
    "beneficiary_swift": "SBICUGKX",
    "reference": "KORE COLLECTIVE - REAL SUNEX LTD - TREASURY TRANSFER",
    "purpose": "Treasury Transfer to Real Sunex Limited",
}

# Transaction 2: Joel Cox @ ABSA Uganda
TRANSACTION_2 = {
    "payment_id": "KC-ABSA-ACH-20260319-36DD5E",
    "kore_id": "KORE-TXN-ABSA-UG-30M-JOEL-COX",
    "uetr": "a70a60ae-49f9-483f-b7ae-c92f5323e0db",
    "amount": 30000000.00,
    "currency": "USD",
    "beneficiary_name": "Joel Cox Advocates",
    "beneficiary_account": "6009525287",
    "beneficiary_bank": "ABSA Bank Uganda Limited",
    "beneficiary_swift": "BARCUGKX",
    "reference": "KORE COLLECTIVE - JOEL COX ADVOCATE - TREASURY TRANSFER",
    "purpose": "Treasury Transfer to Joel Cox Advocate",
}

def generate_lick_signature(data: str) -> str:
    """Generate LICK HMAC signature"""
    import hmac
    import hashlib
    return hmac.new(LICK_HMAC_KEY.encode(), data.encode(), hashlib.sha256).hexdigest()

def update_transaction_source(transaction: Dict[str, Any]) -> Dict[str, Any]:
    """Update transaction with new source account"""
    updated_transaction = transaction.copy()
    updated_transaction.update({
        "source_vault_id": "STANDARD-BANK-SA-OPERATIONAL",
        "source_account_holder": STANDARD_BANK_SA_SOURCE["account_holder"],
        "source_account_name": STANDARD_BANK_SA_SOURCE["account_name"],
        "source_account_number": STANDARD_BANK_SA_SOURCE["account_number"],
        "source_bank_name": STANDARD_BANK_SA_SOURCE["bank_name"],
        "source_branch_code": STANDARD_BANK_SA_SOURCE["branch_code"],
        "source_swift_code": STANDARD_BANK_SA_SOURCE["swift_code"],
        "source_account_type": STANDARD_BANK_SA_SOURCE["account_type"],
        "source_currency": STANDARD_BANK_SA_SOURCE["currency"],
    })
    return updated_transaction

def execute_payment_via_api(transaction: Dict[str, Any]) -> Dict[str, Any]:
    """Execute payment via KoreNet API and retrieve PACS.008"""
    headers = {
        "Authorization": f"Bearer {JWT_BEARER_TOKEN}",
        "Content-Type": "application/json",
        "X-LICK-Signature": generate_lick_signature(json.dumps(transaction)),
    }

    payload = {
        "sourceVaultId": transaction["source_vault_id"],
        "beneficiaryName": transaction["beneficiary_name"],
        "beneficiaryAccount": transaction["beneficiary_account"],
        "amount": transaction["amount"],
        "currency": transaction["currency"],
        "paymentType": "INTERNATIONAL_WIRE",
        "reference": transaction["reference"],
        "signers": ["KORE_OPERATIONS"],
    }

    try:
        response = requests.post(
            f"{KORENET_API_URL}/payment/execute",
            headers=headers,
            json=payload,
            timeout=30
        )

        if response.status_code == 200:
            result = response.json()
            pacs008_txt = result.get("pacs008_customer_copy", "")
            return {
                "status": "SUCCESS",
                "transaction_id": transaction["payment_id"],
                "pacs008_txt": pacs008_txt,
                "api_response": result
            }
        else:
            return {
                "status": "ERROR",
                "transaction_id": transaction["payment_id"],
                "error": f"API Error {response.status_code}: {response.text}"
            }

    except Exception as e:
        return {
            "status": "ERROR",
            "transaction_id": transaction["payment_id"],
            "error": str(e)
        }

def save_pacs008_to_file(transaction_id: str, pacs008_txt: str):
    """Save PACS.008 TXT to file"""
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    filename = f"pacs008_customer_copy_{transaction_id}_{timestamp}.txt"

    with open(filename, "w", encoding="utf-8") as f:
        f.write(pacs008_txt)

    print(f"✅ PACS.008 saved to: {filename}")
    return filename

def main():
    """Main execution"""
    print("=" * 80)
    print("UPDATING SOURCE ACCOUNTS AND RETRIEVING PACS.008")
    print("=" * 80)

    # Update both transactions with new source
    updated_tx1 = update_transaction_source(TRANSACTION_1)
    updated_tx2 = update_transaction_source(TRANSACTION_2)

    print(f"New Source Account: {STANDARD_BANK_SA_SOURCE['account_number']} @ {STANDARD_BANK_SA_SOURCE['bank_name']}")
    print()

    # Execute Transaction 1
    print(f"🔄 Executing Transaction 1: {updated_tx1['payment_id']}")
    result1 = execute_payment_via_api(updated_tx1)

    if result1["status"] == "SUCCESS":
        print(f"✅ Transaction 1 completed successfully")
        if result1["pacs008_txt"]:
            save_pacs008_to_file(updated_tx1["payment_id"], result1["pacs008_txt"])
        else:
            print("⚠️  No PACS.008 TXT returned")
    else:
        print(f"❌ Transaction 1 failed: {result1['error']}")

    print()

    # Execute Transaction 2
    print(f"🔄 Executing Transaction 2: {updated_tx2['payment_id']}")
    result2 = execute_payment_via_api(updated_tx2)

    if result2["status"] == "SUCCESS":
        print(f"✅ Transaction 2 completed successfully")
        if result2["pacs008_txt"]:
            save_pacs008_to_file(updated_tx2["payment_id"], result2["pacs008_txt"])
        else:
            print("⚠️  No PACS.008 TXT returned")
    else:
        print(f"❌ Transaction 2 failed: {result2['error']}")

    print()
    print("=" * 80)
    print("EXECUTION COMPLETE")
    print("=" * 80)

if __name__ == "__main__":
    main()