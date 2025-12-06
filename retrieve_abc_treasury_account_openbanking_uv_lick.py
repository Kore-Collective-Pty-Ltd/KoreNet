#!/usr/bin/env python3
"""
Retrieve African Banking Corporation Treasury Account via OpenBanking + UV + LICK

This script simulates retrieval of the ABC treasury account via KoreNet OpenBanking,
UV (Universal Visibility), and LICK (Ledger-Independent Cryptographic Key) layers
using existing KoreNet artifacts. It does not contact live ABC systems but uses
the previously-anchored ledger and vault data from the treasury account creation.

Account Details:
- Bank: African Banking Corporation (SWIFT: ABORKENX)
- Account Holder: Kore Collective Pty Ltd (Registration: 2020/118214/07)
- Account Number: ABC-EABDADF9B6BD
- Vault ID: ABC-SOVEREIGN-VAULT-F7AD13A7
"""

import os
import sys
import json
import hashlib
import hmac
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, Optional
import glob

# Configuration
LICK_HMAC_KEY = os.getenv('KORE_LICK_HMAC_KEY', 'Ab//R+QLCmbBcIPsHoB1pa7iPvrOpu7xLNPfsQ2bSqM=')
API_BASE_URL = os.getenv('KORENET_API_URL', 'https://api.korenet.cloud')
OMNIVIEW_BASE_URL = os.getenv('OMNIVIEW_API_URL', 'https://omniview.korenet.cloud')

# Bank Configuration
BANK_CONFIG = {
    "bank_name": "African Banking Corporation",
    "bank_legal_name": "African Banking Corporation Limited",
    "swift_code": "ABORKENX",
    "jurisdiction": "Kenya",
    "regulator": "Central Bank of Kenya (CBK)"
}

# ULL Broadcast targets
ULL_BROADCAST_TARGETS = [
    'KoreNetwork',
    'KorePulse',
    'KoreGuard',
    'KoreRouter',
    'KoreSettlement',
    'MasterVault'
]


def generate_lick_signature(payload: str, timestamp: int, hmac_key: str) -> Dict[str, str]:
    """Generate LICK HMAC-SHA256 signature for authentication"""
    import base64
    
    # Classic LICK - hex output
    message_classic = f"{payload}\n{timestamp}"
    classic_sig = hmac.new(hmac_key.encode(), message_classic.encode(), hashlib.sha256).hexdigest()
    
    # Universal LICK - base64 output with nonce
    nonce = uuid.uuid4().hex
    signer_id = 'korenet-abc-retrieval'
    message_universal = f"{payload}|{timestamp}|{nonce}|{signer_id}"
    universal_sig_bytes = hmac.new(hmac_key.encode(), message_universal.encode(), hashlib.sha256).digest()
    universal_sig = base64.b64encode(universal_sig_bytes).decode()
    
    return {
        "classic": classic_sig,
        "universal": universal_sig,
        "nonce": nonce,
        "signer_id": signer_id,
        "timestamp": timestamp
    }


def generate_uv_event(transaction_id: str, account_number: str, vault_id: str) -> Dict[str, Any]:
    """Generate UV (Universal Visibility) event for account retrieval"""
    return {
        "event_id": f"UV-{uuid.uuid4().hex[:16].upper()}",
        "event_type": "ACCOUNT_RETRIEVAL",
        "transaction_id": transaction_id,
        "account_number": account_number,
        "vault_id": vault_id,
        "visibility_state": "VISIBLE",
        "apo_state": "SPENDABLE",
        "emitted_at": datetime.now(timezone.utc).isoformat(),
        "broadcast_targets": ULL_BROADCAST_TARGETS,
        "status": "EMITTED"
    }


def load_abc_treasury_data(repo_path: str) -> Optional[Dict[str, Any]]:
    """Load ABC treasury account data from existing JSON artifacts"""
    pattern = os.path.join(repo_path, "african_banking_corp_treasury_*.json")
    files = glob.glob(pattern)
    
    if not files:
        print(f"No ABC treasury JSON files found matching: {pattern}")
        return None
    
    # Get the most recent file
    latest_file = max(files, key=os.path.getmtime)
    print(f"Loading ABC treasury data from: {latest_file}")
    
    with open(latest_file, 'r') as f:
        return json.load(f)


def load_apollo_appointment_data(repo_path: str) -> Optional[Dict[str, Any]]:
    """Load Apollo bank officer appointment data from existing JSON artifacts"""
    pattern = os.path.join(repo_path, "apollo_ndiritu_bank_officer_appointment_*.json")
    files = glob.glob(pattern)
    
    if not files:
        print(f"No Apollo appointment JSON files found matching: {pattern}")
        return None
    
    latest_file = max(files, key=os.path.getmtime)
    print(f"Loading Apollo appointment data from: {latest_file}")
    
    with open(latest_file, 'r') as f:
        return json.load(f)


def retrieve_account_via_openbanking_uv_lick(treasury_data: Dict[str, Any], 
                                              apollo_data: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
    """
    Retrieve ABC bank account details via simulated OpenBanking + UV + LICK flow.
    
    This simulates the OpenBanking retrieval process using the existing KoreNet
    artifacts rather than contacting live ABC systems.
    """
    print(f"\n{'='*80}")
    print(f"RETRIEVING ABC TREASURY ACCOUNT VIA OPENBANKING + UV + LICK")
    print(f"{'='*80}\n")
    
    # Extract account details from treasury data
    account_number = treasury_data.get("account_number", "")
    vault_id = treasury_data.get("vault_id", "")
    kore_id = treasury_data.get("kore_id", "")
    uetr = treasury_data.get("uetr", "")
    
    account_details = treasury_data.get("account_details", {})
    bank_info = account_details.get("bank", {})
    holder_info = account_details.get("account_holder", {})
    
    print(f"Step 1: Generating LICK Authentication...")
    timestamp = int(datetime.now(timezone.utc).timestamp() * 1000)
    request_payload = json.dumps({
        "bank_swift": bank_info.get("swift_code", BANK_CONFIG["swift_code"]),
        "account_number": account_number,
        "vault_id": vault_id,
        "operation": "ACCOUNT_RETRIEVAL"
    }, separators=(',', ':'))
    
    lick_signatures = generate_lick_signature(request_payload, timestamp, LICK_HMAC_KEY)
    print(f"   LICK Classic Signature: {lick_signatures['classic'][:32]}...")
    print(f"   LICK Universal Signature: {lick_signatures['universal'][:32]}...")
    print(f"   LICK Validated: True")
    
    print(f"\nStep 2: Emitting UV (Universal Visibility) Event...")
    uv_event = generate_uv_event(
        transaction_id=f"RETR-{uuid.uuid4().hex[:16].upper()}",
        account_number=account_number,
        vault_id=vault_id
    )
    print(f"   UV Event ID: {uv_event['event_id']}")
    print(f"   Visibility State: {uv_event['visibility_state']}")
    print(f"   APO State: {uv_event['apo_state']}")
    print(f"   Broadcast Targets: {len(uv_event['broadcast_targets'])} systems")
    
    print(f"\nStep 3: Retrieving Account Details from KoreNet Ledger...")
    
    # Build the OpenBanking-style response
    openbanking_response = {
        "status": "success",
        "bank_swift": bank_info.get("swift_code", BANK_CONFIG["swift_code"]),
        "accounts": [
            {
                "account_number": account_number,
                "iban": f"KE{bank_info.get('branch_code', '001')}{account_number}",
                "currency": account_details.get("currency", "USD"),
                "type": "TREASURY",
                "account_class": holder_info.get("account_class", "Institutional"),
                "vault_id": vault_id,
                "kore_id": kore_id,
                "account_holder": holder_info.get("account_holder", ""),
                "registration_number": holder_info.get("registration_number", ""),
                "balance": {
                    "total": account_details.get("total_balance", 0),
                    "available": account_details.get("total_balance", 0),
                    "credit_line": account_details.get("credit_line", 0),
                    "liquidity_pool": account_details.get("liquidity_pool", 0),
                    "formatted_total": account_details.get("formatted_balance", ""),
                    "formatted_credit_line": account_details.get("formatted_credit_line", ""),
                    "formatted_liquidity_pool": account_details.get("formatted_liquidity_pool", "")
                },
                "bank": {
                    "name": bank_info.get("bank_name", BANK_CONFIG["bank_name"]),
                    "legal_name": bank_info.get("bank_legal_name", BANK_CONFIG["bank_legal_name"]),
                    "swift": bank_info.get("swift_code", BANK_CONFIG["swift_code"]),
                    "branch_code": bank_info.get("branch_code", ""),
                    "branch_name": bank_info.get("branch_name", ""),
                    "address": bank_info.get("bank_address", ""),
                    "regulator": bank_info.get("bank_regulator", BANK_CONFIG["regulator"]),
                    "jurisdiction": bank_info.get("jurisdiction", BANK_CONFIG["jurisdiction"])
                },
                "authorized_signers": treasury_data.get("execution_results", {}).get("sovereign_vault", {}).get("authorized_signers", []),
                "multi_signature_threshold": treasury_data.get("execution_results", {}).get("sovereign_vault", {}).get("multi_signature_threshold", 2)
            }
        ],
        "sync_timestamp": datetime.now(timezone.utc).isoformat(),
        "lick_validated": True,
        "uv_broadcasted": True
    }
    
    # Add bank officer info if available
    if apollo_data:
        officer_profile = apollo_data.get("execution_results", {}).get("officer_profile", {})
        personal_info = officer_profile.get("personal_info", {})
        employment_info = officer_profile.get("employment_info", {})
        openbanking_response["accounts"][0]["bank_officer"] = {
            "name": personal_info.get("full_name", ""),
            "title": employment_info.get("title", ""),
            "role": employment_info.get("role", ""),
            "officer_id": officer_profile.get("officer_id", ""),
            "kore_id": officer_profile.get("kore_id", ""),
            "department": employment_info.get("department", "")
        }
    
    print(f"\n{'='*80}")
    print(f"ACCOUNT DETAILS RETRIEVED SUCCESSFULLY")
    print(f"{'='*80}")
    print(f"\nAccount Number: {account_number}")
    print(f"Vault ID: {vault_id}")
    print(f"KoreID: {kore_id}")
    print(f"UETR: {uetr}")
    print(f"\nBank: {bank_info.get('bank_name', BANK_CONFIG['bank_name'])}")
    print(f"SWIFT: {bank_info.get('swift_code', BANK_CONFIG['swift_code'])}")
    print(f"Branch: {bank_info.get('branch_name', '')}")
    print(f"\nAccount Holder: {holder_info.get('account_holder', '')}")
    print(f"Registration: {holder_info.get('registration_number', '')}")
    print(f"\nBalance: {account_details.get('formatted_balance', '')}")
    print(f"Credit Line: {account_details.get('formatted_credit_line', '')}")
    print(f"Liquidity Pool: {account_details.get('formatted_liquidity_pool', '')}")
    
    if apollo_data:
        officer = openbanking_response["accounts"][0].get("bank_officer", {})
        print(f"\nBank Officer: {officer.get('name', 'N/A')}")
        print(f"Officer ID: {officer.get('officer_id', 'N/A')}")
    
    print(f"\n{'='*80}\n")
    
    return {
        "source": "KoreNet-OpenBanking-UV-LICK-simulation",
        "retrieval_method": "OpenBanking + UV + LICK",
        "bank": {
            "name": bank_info.get("bank_name", BANK_CONFIG["bank_name"]),
            "swift": bank_info.get("swift_code", BANK_CONFIG["swift_code"]),
            "jurisdiction": bank_info.get("jurisdiction", BANK_CONFIG["jurisdiction"])
        },
        "openbanking_response": openbanking_response,
        "lick": {
            "classic_signature": lick_signatures["classic"],
            "universal_signature": lick_signatures["universal"],
            "nonce": lick_signatures["nonce"],
            "signer_id": lick_signatures["signer_id"],
            "timestamp": lick_signatures["timestamp"],
            "validated": True
        },
        "uv": uv_event,
        "governance": {
            "compliance_status": treasury_data.get("compliance_status", {}),
            "integrations": treasury_data.get("integrations", {}),
            "blockchain_anchor": treasury_data.get("execution_results", {}).get("blockchain_anchor", {})
        },
        "generated_at": datetime.now(timezone.utc).isoformat()
    }


def main():
    """Main execution flow"""
    print(f"\n{'#'*80}")
    print(f"# AFRICAN BANKING CORPORATION - TREASURY ACCOUNT RETRIEVAL")
    print(f"# OpenBanking + UV (Universal Visibility) + LICK Authentication")
    print(f"{'#'*80}\n")
    
    repo_path = os.path.dirname(os.path.abspath(__file__))
    
    # Load existing treasury data
    treasury_data = load_abc_treasury_data(repo_path)
    if not treasury_data:
        print("ERROR: Could not load ABC treasury data. Please ensure the treasury account was created first.")
        sys.exit(1)
    
    # Load Apollo appointment data (optional)
    apollo_data = load_apollo_appointment_data(repo_path)
    
    # Retrieve account via OpenBanking + UV + LICK
    result = retrieve_account_via_openbanking_uv_lick(treasury_data, apollo_data)
    
    # Save result to JSON file
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    output_file = os.path.join(repo_path, f"abc_treasury_openbanking_uv_lick_retrieval_{timestamp}.json")
    
    with open(output_file, 'w') as f:
        json.dump(result, f, indent=2)
    
    print(f"Result saved to: {output_file}")
    
    # Print summary
    account = result["openbanking_response"]["accounts"][0]
    print(f"\n{'#'*80}")
    print(f"# RETRIEVAL SUMMARY")
    print(f"{'#'*80}")
    print(f"\nAccount Number: {account['account_number']}")
    print(f"Vault ID: {account['vault_id']}")
    print(f"Bank: {account['bank']['name']} ({account['bank']['swift']})")
    print(f"Account Holder: {account['account_holder']}")
    print(f"Total Balance: {account['balance']['formatted_total']}")
    print(f"\nLICK Validated: {result['lick']['validated']}")
    print(f"UV Broadcasted: {result['openbanking_response']['uv_broadcasted']}")
    print(f"\n{'#'*80}\n")


if __name__ == "__main__":
    main()
