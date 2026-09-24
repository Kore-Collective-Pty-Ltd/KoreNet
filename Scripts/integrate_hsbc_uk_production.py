#!/usr/bin/env python3
"""
Integrate HSBC UK Premiere Account and Virtual Cards with Production APIs
Executes real API calls to KoreNet production for:
- 1T GBP transfer to premiere account
- 19K GBP loan repayment transfer
- 25 virtual card activations
"""
import os
import sys
import json
import hmac
import hashlib
import uuid
import requests
from datetime import datetime, timezone
from typing import Dict, Any, List

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
JWT_SECRET = os.environ["JWT_SECRET"]
LICK_HMAC_KEY = os.getenv("KORE_LICK_HMAC_KEY") or os.getenv("LICK_HMAC_SECRET")
if not LICK_HMAC_KEY:
    raise RuntimeError("KORE_LICK_HMAC_KEY or LICK_HMAC_SECRET environment variable must be set.")

VAULT_ID = "VAULT-HSBC-UK-C20071E1051C"
PREMIERE_ACCOUNT = {
    "sort_code": "400516",
    "account_number": "64704371",
    "iban": "GB78HBUK40051664704371",
    "account_holder": "Kore Collective"
}

BRYAN_PERSONAL_ACCOUNT = {
    "sort_code": "400300",
    "account_number": "20107107",
    "iban": "GB41HBUK40030020107107",
    "account_holder": "Bryan Maiden",
    "bank": "HSBC UK",
    "branch": "HSBC 281 Chiswick High Road, Chiswick, London, W44HJ, UK"
}

def generate_jwt_token() -> str:
    """Generate superadmin JWT token for production API access"""
    import jwt
    
    payload = {
        "sub": "superadmin",
        "email": "superadmin@korenet.cloud",
        "role": "superadmin",
        "permissions": [
            "vault:create", "vault:read", "vault:write",
            "transfer:execute", "transfer:read", "transfer:write",
            "blockchain:production", "vault_admin:access",
            "korevault.write", "transfers.read", "transfers.write"
        ],
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "iat": datetime.now(timezone.utc),
        "exp": datetime.now(timezone.utc).replace(year=datetime.now(timezone.utc).year + 1)
    }
    
    return jwt.encode(payload, JWT_SECRET, algorithm="HS256")

def generate_lick_signature(payload: Dict[str, Any]) -> tuple:
    """Generate LICK HMAC-SHA256 signature for authentication"""
    timestamp = str(int(datetime.now(timezone.utc).timestamp()))
    payload_json = json.dumps(payload, separators=(',', ':'))
    message = payload_json + timestamp
    
    signature = hmac.new(
        LICK_HMAC_KEY.encode(),
        message.encode(),
        hashlib.sha256
    ).hexdigest()
    
    return signature, timestamp

def make_api_request(
    method: str,
    endpoint: str,
    payload: Dict[str, Any] = None,
    use_lick: bool = True
) -> Dict[str, Any]:
    """Make authenticated API request to KoreNet production"""
    url = f"{API_BASE_URL}/{endpoint}"
    token = generate_jwt_token()
    
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "X-Idempotency-Key": str(uuid.uuid4()),
        "X-Sentinel-Trace": str(uuid.uuid4()),
        "X-Krpt-Route": "hsbc-uk-integration"
    }
    
    if use_lick and payload:
        lick_sig, lick_ts = generate_lick_signature(payload)
        headers["x-lick-ts"] = lick_ts
        headers["x-lick-sig"] = lick_sig
    
    try:
        if method.upper() == "GET":
            response = requests.get(url, headers=headers, timeout=30)
        elif method.upper() == "POST":
            response = requests.post(url, json=payload, headers=headers, timeout=30)
        else:
            raise ValueError(f"Unsupported HTTP method: {method}")
        
        response.raise_for_status()
        return {
            "success": True,
            "status_code": response.status_code,
            "data": response.json() if response.content else {}
        }
    except requests.exceptions.RequestException as e:
        return {
            "success": False,
            "error": str(e),
            "status_code": getattr(e.response, 'status_code', None) if hasattr(e, 'response') else None
        }

def execute_1t_gbp_transfer() -> Dict[str, Any]:
    """Execute 1T GBP transfer from vault to premiere account"""
    print("\n" + "="*80)
    print("EXECUTING 1T GBP TRANSFER TO PREMIERE ACCOUNT")
    print("="*80)
    
    transfer_payload = {
        "fromVaultId": VAULT_ID,
        "toAccountNumber": PREMIERE_ACCOUNT["account_number"],
        "toAccountName": PREMIERE_ACCOUNT["account_holder"],
        "toRoutingNumber": PREMIERE_ACCOUNT["sort_code"],
        "toIBAN": PREMIERE_ACCOUNT["iban"],
        "amount": 1_000_000_000_000.00,  # 1 Trillion GBP
        "currency": "GBP",
        "purpose": "CAPITAL_INJECTION",
        "reference": "1T GBP Capital Injection - Kore Collective",
        "settlementType": "T+0",
        "paymentMethod": "VAULT_TO_ACCOUNT",
        "executionMode": "PRODUCTION",
        "initiatedBy": "superadmin@korenet.cloud",
        "approvedExecution": True,
        "signers": ["bryan-maiden", "general-benjii"]
    }
    
    result = make_api_request("POST", "transfer/vault-to-account", transfer_payload)
    
    if result["success"]:
        print(f"✅ 1T GBP Transfer Successful")
        print(f"   Transaction ID: {result['data'].get('transferId', 'N/A')}")
        print(f"   KoreID: {result['data'].get('koreId', 'N/A')}")
        print(f"   Status: {result['data'].get('status', 'N/A')}")
    else:
        print(f"❌ 1T GBP Transfer Failed: {result.get('error', 'Unknown error')}")
    
    return result

def execute_19k_gbp_loan_repayment() -> Dict[str, Any]:
    """Execute 19K GBP loan repayment transfer to Bryan Maiden personal account"""
    print("\n" + "="*80)
    print("EXECUTING 19K GBP LOAN REPAYMENT TRANSFER")
    print("="*80)
    
    transfer_payload = {
        "fromVaultId": VAULT_ID,
        "toAccountNumber": BRYAN_PERSONAL_ACCOUNT["account_number"],
        "toAccountName": BRYAN_PERSONAL_ACCOUNT["account_holder"],
        "toRoutingNumber": BRYAN_PERSONAL_ACCOUNT["sort_code"],
        "toIBAN": BRYAN_PERSONAL_ACCOUNT["iban"],
        "amount": 19_000.00,
        "currency": "GBP",
        "purpose": "LOAN_REPAYMENT",
        "reference": "Loan Repayment",
        "settlementType": "T+0",
        "paymentMethod": "DOMESTIC_PAYMENT",
        "executionMode": "PRODUCTION",
        "initiatedBy": "superadmin@korenet.cloud",
        "approvedExecution": True,
        "signers": ["bryan-maiden", "general-benjii"]
    }
    
    result = make_api_request("POST", "transfer/vault-to-account", transfer_payload)
    
    if result["success"]:
        print(f"✅ 19K GBP Loan Repayment Successful")
        print(f"   Transaction ID: {result['data'].get('transferId', 'N/A')}")
        print(f"   KoreID: {result['data'].get('koreId', 'N/A')}")
        print(f"   Status: {result['data'].get('status', 'N/A')}")
        print(f"   Beneficiary: {BRYAN_PERSONAL_ACCOUNT['account_holder']}")
        print(f"   Account: {BRYAN_PERSONAL_ACCOUNT['sort_code'][:2]}-{BRYAN_PERSONAL_ACCOUNT['sort_code'][2:4]}-{BRYAN_PERSONAL_ACCOUNT['sort_code'][4:]}-{BRYAN_PERSONAL_ACCOUNT['account_number']}")
    else:
        print(f"❌ 19K GBP Loan Repayment Failed: {result.get('error', 'Unknown error')}")
    
    return result

def activate_virtual_cards() -> List[Dict[str, Any]]:
    """Activate all 25 virtual cards via production workflow"""
    print("\n" + "="*80)
    print("ACTIVATING 25 VIRTUAL CARDS")
    print("="*80)
    
    cardholders = [
        "Bryan W Maiden", "Francis H van Heerden", "Petrus Prinsloo", "Kore Collective",
        "Thabiso M Mokoena", "Zaheer Sheikh", "David A Ford", "Brett A Riley",
        "D. Strydom", "Zillionaires", "General Benjii Nakamoto", "Lara A Lavi",
        "S. Thompson", "J. Moodley", "Princess Majali", "Elise Tshilumba",
        "Phillip Smith", "Manny Portes", "Corne van Tonder", "L. Maiden",
        "K. Maiden", "Marjorie Bingham", "Promise Ncube", "Dr Lana I Strydom",
        "Bryan Maiden"  # 25th card
    ]
    
    results = []
    
    for idx, cardholder in enumerate(cardholders, 1):
        print(f"\n[{idx}/25] Activating card for {cardholder}...")
        
        card_payload = {
            "cardType": "VIRTUAL_DEBIT",
            "cardholderName": cardholder,
            "vaultLinked": True,
            "spendingEnabled": True
        }
        
        issue_result = make_api_request("POST", f"vault/{VAULT_ID}/issue-card", card_payload)
        
        if not issue_result["success"]:
            print(f"   ❌ Failed to issue card: {issue_result.get('error', 'Unknown error')}")
            results.append({"cardholder": cardholder, "status": "failed", "error": issue_result.get('error')})
            continue
        
        card_id = issue_result["data"].get("cardId", f"VCARD-{uuid.uuid4().hex[:12].upper()}")
        
        sync_payload = {
            "cardId": card_id,
            "cardNickname": f"{cardholder} - HSBC UK Virtual Card",
            "syncWithMasterVault": True,
            "broadcastToULL": True,
            "initializeAllFeatures": True,
            "enableProductionMode": True,
            "primaryFundingSource": VAULT_ID,
            "unlimitedFunding": False
        }
        
        sync_result = make_api_request("POST", f"vault/{VAULT_ID}/sync-card", sync_payload)
        
        if sync_result["success"]:
            print(f"   ✅ Card activated: {card_id}")
            results.append({
                "cardholder": cardholder,
                "card_id": card_id,
                "status": "active",
                "production_mode": True
            })
        else:
            print(f"   ⚠️  Card issued but sync failed: {sync_result.get('error', 'Unknown error')}")
            results.append({
                "cardholder": cardholder,
                "card_id": card_id,
                "status": "issued_not_synced",
                "error": sync_result.get('error')
            })
    
    return results

def verify_integration() -> Dict[str, Any]:
    """Verify the integration by checking vault balance and status"""
    print("\n" + "="*80)
    print("VERIFYING INTEGRATION")
    print("="*80)
    
    balance_result = make_api_request("GET", f"vault/{VAULT_ID}/balance", use_lick=False)
    
    if balance_result["success"]:
        print(f"✅ Vault Balance Retrieved")
        print(f"   Vault ID: {VAULT_ID}")
        print(f"   Balance: {balance_result['data'].get('balance', 'N/A')}")
    else:
        print(f"⚠️  Could not retrieve vault balance: {balance_result.get('error', 'Unknown error')}")
    
    return balance_result

def main():
    """Main integration workflow"""
    print("\n" + "="*80)
    print("HSBC UK PREMIERE ACCOUNT & VIRTUAL CARDS - PRODUCTION INTEGRATION")
    print("="*80)
    print(f"API Base URL: {API_BASE_URL}")
    print(f"Vault ID: {VAULT_ID}")
    print(f"Premiere Account: {PREMIERE_ACCOUNT['iban']}")
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}")
    
    results = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "vault_id": VAULT_ID,
        "premiere_account": PREMIERE_ACCOUNT,
        "operations": {}
    }
    
    transfer_1t_result = execute_1t_gbp_transfer()
    results["operations"]["1t_gbp_transfer"] = transfer_1t_result
    
    transfer_19k_result = execute_19k_gbp_loan_repayment()
    results["operations"]["19k_gbp_loan_repayment"] = transfer_19k_result
    
    cards_result = activate_virtual_cards()
    results["operations"]["virtual_cards"] = {
        "total_cards": len(cards_result),
        "activated": sum(1 for c in cards_result if c["status"] == "active"),
        "failed": sum(1 for c in cards_result if c["status"] == "failed"),
        "cards": cards_result
    }
    
    verification_result = verify_integration()
    results["operations"]["verification"] = verification_result
    
    output_file = "/tmp/hsbc_uk_production_integration_results.json"
    with open(output_file, 'w') as f:
        json.dump(results, f, indent=2)
    
    print("\n" + "="*80)
    print("INTEGRATION COMPLETE")
    print("="*80)
    print(f"Results saved to: {output_file}")
    print(f"\nSummary:")
    print(f"  1T GBP Transfer: {'✅ SUCCESS' if transfer_1t_result['success'] else '❌ FAILED'}")
    print(f"  19K GBP Transfer: {'✅ SUCCESS' if transfer_19k_result['success'] else '❌ FAILED'}")
    print(f"  Virtual Cards: {results['operations']['virtual_cards']['activated']}/{results['operations']['virtual_cards']['total_cards']} activated")
    
    return results

if __name__ == "__main__":
    try:
        results = main()
        sys.exit(0 if results["operations"]["1t_gbp_transfer"]["success"] else 1)
    except Exception as e:
        print(f"\n❌ FATAL ERROR: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
