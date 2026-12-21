#!/usr/bin/env python3
"""
Execute 15K GBP Payment from HSBC UK Premiere Account to Bryan Maiden Personal Account
T+0 Settlement via Production API
"""
import os
import sys
import json
import hmac
import hashlib
import uuid
import requests
from datetime import datetime, timezone

from payment_idempotency import (
    DuplicateSubmission,
    IndeterminateSubmission,
    PaymentConflict,
    payment_post,
)

API_BASE_URL = "https://api.korenet.cloud/api"
JWT_SECRET = os.environ["KORENET_CARDS_JWT_SECRET"]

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

VAULT_ID = "VAULT-HSBC-UK-C20071E1051C"
LICK_HMAC_KEY = os.getenv("KORE_LICK_HMAC_KEY") or os.getenv("LICK_HMAC_SECRET")
if not LICK_HMAC_KEY:
    raise RuntimeError("KORE_LICK_HMAC_KEY or LICK_HMAC_SECRET environment variable must be set.")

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

def generate_lick_signature(payload: dict) -> tuple:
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

def execute_15k_gbp_payment():
    """Execute 15K GBP payment from premiere account to Bryan Maiden personal account"""
    print("\n" + "="*80)
    print("EXECUTING 15K GBP PAYMENT")
    print("="*80)
    print(f"From: {PREMIERE_ACCOUNT['iban']} ({PREMIERE_ACCOUNT['account_holder']})")
    print(f"To: {BRYAN_PERSONAL_ACCOUNT['iban']} ({BRYAN_PERSONAL_ACCOUNT['account_holder']})")
    print(f"Amount: GBP 15,000.00")
    print(f"Settlement: T+0")
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}")
    print("="*80)
    
    transfer_payload = {
        "fromVaultId": VAULT_ID,
        "toAccountNumber": BRYAN_PERSONAL_ACCOUNT["account_number"],
        "toAccountName": BRYAN_PERSONAL_ACCOUNT["account_holder"],
        "toRoutingNumber": BRYAN_PERSONAL_ACCOUNT["sort_code"],
        "toIBAN": BRYAN_PERSONAL_ACCOUNT["iban"],
        "amount": 15_000.00,
        "currency": "GBP",
        "purpose": "PAYMENT",
        "reference": "Payment to Bryan Maiden",
        "settlementType": "T+0",
        "paymentMethod": "DOMESTIC_PAYMENT",
        "executionMode": "PRODUCTION",
        "initiatedBy": "superadmin@korenet.cloud",
        "approvedExecution": True,
        "signers": ["bryan-maiden", "general-benjii"]
    }
    
    token = generate_jwt_token()
    lick_sig, lick_ts = generate_lick_signature(transfer_payload)
    
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "X-Idempotency-Key": str(uuid.uuid4()),
        "X-Sentinel-Trace": str(uuid.uuid4()),
        "X-Krpt-Route": "hsbc-uk-payment",
        "x-lick-ts": lick_ts,
        "x-lick-sig": lick_sig
    }
    
    url = f"{API_BASE_URL}/transfer/vault-to-account"

    # Durable idempotency: keyed on (payment_id, instruction_hash) BEFORE
    # dispatch. A retry after an ambiguous timeout must NOT create a second
    # payment — the guard records acknowledged/indeterminate outcomes.
    import hashlib as _hl

    _pid_src = (
        f"{VAULT_ID}|{transfer_payload['amount']}|{transfer_payload['currency']}|"
        f"{transfer_payload['toIBAN']}|{transfer_payload['reference']}"
    )
    payment_id = "hsbc-uk-gbp-" + _hl.sha256(_pid_src.encode()).hexdigest()[:16]

    try:
        print("\n📤 Sending payment request to production API...")
        response = payment_post(
            url,
            payment_id=payment_id,
            instruction=transfer_payload,
            json=transfer_payload,
            headers=headers,
            timeout=30,
        )
        response.raise_for_status()
        
        result = response.json()
        
        print("\n✅ PAYMENT SUCCESSFUL")
        print("="*80)
        print(f"Transaction ID: {result.get('transferId', 'N/A')}")
        print(f"KoreID: {result.get('koreId', 'N/A')}")
        print(f"Status: {result.get('status', 'N/A')}")
        print(f"Amount: GBP {result.get('amount', 0):,.2f}")
        print(f"Beneficiary: {BRYAN_PERSONAL_ACCOUNT['account_holder']}")
        print(f"Account: {BRYAN_PERSONAL_ACCOUNT['sort_code'][:2]}-{BRYAN_PERSONAL_ACCOUNT['sort_code'][2:4]}-{BRYAN_PERSONAL_ACCOUNT['sort_code'][4:]}-{BRYAN_PERSONAL_ACCOUNT['account_number']}")
        print(f"Branch: {BRYAN_PERSONAL_ACCOUNT['branch']}")
        print(f"PDF Documentation: {'Enqueued' if result.get('pdfEnqueued') else 'Not Enqueued'}")
        print(f"Timestamp: {result.get('timestamp', 'N/A')}")
        print("="*80)
        
        output = {
            "success": True,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "transfer": result,
            "source_account": PREMIERE_ACCOUNT,
            "destination_account": BRYAN_PERSONAL_ACCOUNT
        }
        
        output_file = "/tmp/hsbc_uk_15k_gbp_payment_results.json"
        with open(output_file, 'w') as f:
            json.dump(output, f, indent=2)
        
        print(f"\n💾 Results saved to: {output_file}")
        
        return output
        
    except (DuplicateSubmission, IndeterminateSubmission, PaymentConflict) as e:
        print(f"\n🛑 PAYMENT NOT DISPATCHED (idempotency guard): {e}")
        return {
            "success": False,
            "error": f"idempotency: {e}",
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }
    except requests.exceptions.RequestException as e:
        print(f"\n❌ PAYMENT FAILED")
        print(f"Error: {e}")
        if hasattr(e, 'response') and e.response is not None:
            print(f"Status Code: {e.response.status_code}")
            print(f"Response: {e.response.text}")
        
        return {
            "success": False,
            "error": str(e),
            "timestamp": datetime.now(timezone.utc).isoformat()
        }

def main():
    print("\n" + "="*80)
    print("HSBC UK PREMIERE ACCOUNT - 15K GBP PAYMENT")
    print("="*80)
    
    result = execute_15k_gbp_payment()
    
    return result

if __name__ == "__main__":
    try:
        result = main()
        sys.exit(0 if result.get("success") else 1)
    except Exception as e:
        print(f"\n❌ FATAL ERROR: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
