#!/usr/bin/env python3
"""
ABSA Sovereign Vault Pairing with Deed of Assignment Broadcast

This script executes the comprehensive ABSA sovereign vault pairing workflow including:
- Bank account pairing with STP ledger-sync
- Joint escrow creation with 100M rand
- Deed of assignment creation and broadcast
- Proof of reserves with treasury reservation
- Phase A ULL broadcast (pre-transfer validation)
- Escrow settlement initiation
- 20M rand T+0 drawdown
- Phase B ULL broadcast (post-settlement)
- Comprehensive KIP PDF pack generation
- Universal LICK signatures for all operations

Usage:
    python3 execute_absa_sovereign_vault_pairing.py
"""

import os
import sys
import json
import hmac
import hashlib
import time
import requests
from datetime import datetime
from typing import Dict, Any

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
BEARER_TOKEN = os.getenv("KORENET_PROD_TOKEN", os.getenv("JWT_BEARER", ""))
LICK_HMAC_KEY = os.getenv("KORE_LICK_HMAC_KEY", "")

def generate_lick_signature(body: str, timestamp: str, secret: str) -> str:
    """Generate LICK HMAC-SHA256 signature for request authentication."""
    message = body + timestamp
    signature = hmac.new(
        secret.encode('utf-8'),
        message.encode('utf-8'),
        hashlib.sha256
    ).hexdigest()
    return signature

def execute_absa_sovereign_vault_pairing(
    bank_account_number: str,
    escrow_amount: float,
    drawdown_amount: float,
    account_holder: str = "Martin Hennig Attorneys",
    branch_code: str = "632005",
    bank_name: str = "ABSA Bank Limited",
    currency: str = "ZAR"
) -> Dict[str, Any]:
    """
    Execute comprehensive ABSA sovereign vault pairing workflow.
    
    Args:
        bank_account_number: ABSA bank account number
        escrow_amount: Amount to transfer into escrow (e.g., 100000000 for 100M rand)
        drawdown_amount: Amount to drawdown (e.g., 20000000 for 20M rand)
        account_holder: Account holder name
        branch_code: ABSA branch code
        bank_name: Bank name
        currency: Currency code (default: ZAR)
    
    Returns:
        Dictionary containing workflow result with all identifiers and signatures
    """
    
    print("=" * 80)
    print("ABSA SOVEREIGN VAULT PAIRING WORKFLOW")
    print("=" * 80)
    print(f"Account: {account_holder}")
    print(f"Account Number: {bank_account_number}")
    print(f"Branch Code: {branch_code}")
    print(f"Bank: {bank_name}")
    print(f"Escrow Amount: {escrow_amount:,.2f} {currency}")
    print(f"Drawdown Amount: {drawdown_amount:,.2f} {currency}")
    print("=" * 80)
    print()
    
    payload = {
        "bankAccountNumber": bank_account_number,
        "escrowAmount": escrow_amount,
        "drawdownAmount": drawdown_amount,
        "accountHolder": account_holder,
        "branchCode": branch_code,
        "bankName": bank_name,
        "currency": currency,
        "idempotencyKey": f"ABSA-{int(time.time())}-{os.urandom(4).hex()}"
    }
    
    body_json = json.dumps(payload, separators=(',', ':'))
    
    timestamp = str(int(time.time()))
    
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {BEARER_TOKEN}",
        "x-sentinel-trace": f"ABSA-WORKFLOW-{int(time.time())}",
        "x-krpt-route": "absa-sovereign-escrow"
    }
    
    if LICK_HMAC_KEY:
        lick_signature = generate_lick_signature(body_json, timestamp, LICK_HMAC_KEY)
        headers["x-lick-ts"] = timestamp
        headers["x-lick-sig"] = lick_signature
        print("✓ LICK authentication headers generated")
    else:
        print("⚠ Warning: LICK HMAC key not found - proceeding without LICK headers")
    
    print()
    
    endpoint = f"{API_BASE_URL}/api/v1/workflows/absa-sovereign-escrow-with-deed-broadcast"
    
    print(f"Executing workflow: POST {endpoint}")
    print()
    
    try:
        response = requests.post(
            endpoint,
            headers=headers,
            data=body_json,
            timeout=300
        )
        
        print(f"Response Status: {response.status_code}")
        print()
        
        if response.status_code in [200, 201]:
            result = response.json()
            
            print("=" * 80)
            print("WORKFLOW COMPLETED SUCCESSFULLY")
            print("=" * 80)
            print()
            
            print(f"Operation ID: {result.get('operationId', 'N/A')}")
            print(f"Vault ID: {result.get('vaultId', 'N/A')}")
            print(f"Bank Pairing ID: {result.get('bankPairingId', 'N/A')}")
            print(f"Treasury Hold ID: {result.get('treasuryHoldId', 'N/A')}")
            print(f"Proof of Reserves Hash: {result.get('proofOfReservesHash', 'N/A')[:32]}...")
            print(f"Escrow ID: {result.get('escrowId', 'N/A')}")
            print(f"Deed ID: {result.get('deedId', 'N/A')}")
            print()
            
            print("ULL Broadcasts:")
            print(f"  Phase A (Pre-Transfer): {result.get('phaseABroadcastId', 'N/A')}")
            print(f"  Phase B (Post-Settlement): {result.get('phaseBBroadcastId', 'N/A')}")
            print()
            
            print("Settlement Details:")
            print(f"  UETR: {result.get('uetr', 'N/A')}")
            print(f"  Bank Instruction Reference: {result.get('bankInstructionReference', 'N/A')}")
            print(f"  Drawdown UETR: {result.get('drawdownUetr', 'N/A')}")
            print()
            
            print(f"KIP PDF Pack: {result.get('kipPdfPath', 'N/A')}")
            print()
            
            lick_signatures = result.get('lickSignatures', {})
            if lick_signatures:
                print(f"LICK Signatures Generated: {len(lick_signatures)}")
                print("  Operations signed:")
                for operation, signature in lick_signatures.items():
                    print(f"    - {operation}: {signature[:40]}...")
                print()
            
            execution_steps = result.get('executionSteps', [])
            if execution_steps:
                print(f"Execution Steps ({len(execution_steps)}):")
                for i, step in enumerate(execution_steps, 1):
                    print(f"  {i}. {step}")
                print()
            
            print("=" * 80)
            
            return result
            
        else:
            print("=" * 80)
            print("WORKFLOW FAILED")
            print("=" * 80)
            print()
            print(f"Status Code: {response.status_code}")
            print(f"Response: {response.text}")
            print()
            
            return {
                "success": False,
                "error": response.text,
                "statusCode": response.status_code
            }
    
    except requests.exceptions.Timeout:
        print("ERROR: Request timed out after 300 seconds")
        return {"success": False, "error": "Request timeout"}
    
    except requests.exceptions.RequestException as e:
        print(f"ERROR: Request failed: {str(e)}")
        return {"success": False, "error": str(e)}
    
    except Exception as e:
        print(f"ERROR: Unexpected error: {str(e)}")
        return {"success": False, "error": str(e)}

def main():
    """Main execution function."""
    
    if not BEARER_TOKEN:
        print("ERROR: KORENET_PROD_TOKEN or JWT_BEARER environment variable not set")
        print("Please set the Bearer token for authentication")
        sys.exit(1)
    
    bank_account_number = "4055241203"
    account_holder = "Martin Hennig Attorneys"
    branch_code = "632005"
    bank_name = "ABSA Bank Limited"
    
    escrow_amount = 100000000.00  # 100M rand
    drawdown_amount = 20000000.00  # 20M rand
    currency = "ZAR"
    
    result = execute_absa_sovereign_vault_pairing(
        bank_account_number=bank_account_number,
        escrow_amount=escrow_amount,
        drawdown_amount=drawdown_amount,
        account_holder=account_holder,
        branch_code=branch_code,
        bank_name=bank_name,
        currency=currency
    )
    
    if result.get('success', False) or result.get('operationId'):
        output_file = f"/tmp/absa_sovereign_vault_pairing_{int(time.time())}.json"
        with open(output_file, 'w') as f:
            json.dump(result, f, indent=2)
        print(f"Result saved to: {output_file}")
        print()
    
    sys.exit(0 if result.get('success', False) or result.get('operationId') else 1)

if __name__ == "__main__":
    main()
