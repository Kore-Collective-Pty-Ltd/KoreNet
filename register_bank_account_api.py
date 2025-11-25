#!/usr/bin/env python3
"""
Register Spartan Global Barclays bank account via KoreNet REST API.
Uses superadmin JWT token for authentication.
"""

import jwt
import requests
import json
import os
from datetime import datetime, timedelta

def generate_superadmin_token(secret):
    """Generate superadmin JWT token with enhanced permissions."""
    payload = {
        "sub": "superadmin",
        "email": "superadmin@korenet.cloud",
        "role": "superadmin",
        "permissions": [
            "vault:create",
            "vault:read",
            "vault:write",
            "transfer:execute",
            "transfer:read",
            "transfer:write",
            "blockchain:production",
            "vault_admin:access",
            "korevault.write",
            "bank:register"
        ],
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "iat": datetime.utcnow(),
        "exp": datetime.utcnow() + timedelta(hours=24)
    }
    
    token = jwt.encode(payload, secret, algorithm="HS256")
    return token

def register_bank_account_via_api():
    """Register bank account via REST API."""
    
    jwt_secret = os.getenv("JWT_SECRET", "Notmycircus_NotmyMonkeys")
    vault_id = os.getenv("VAULT_ID", "BARC-INSTITUTIONAL-7C2D4E6F")
    bank_name = os.getenv("BANK_NAME", "Barclays Plc London")
    swift_code = os.getenv("SWIFT_CODE", "BARCGB22")
    routing_number = os.getenv("ROUTING_NUMBER", "200000")
    iban = os.getenv("IBAN", "PENDING-ASSIGNMENT")
    account_number = os.getenv("ACCOUNT_NUMBER", "PENDING-ASSIGNMENT")
    authorized_signers_str = os.getenv("AUTHORIZED_SIGNERS", "Craig Ard,Spartan Global Inc")
    authorized_signers = [s.strip() for s in authorized_signers_str.split(",")]
    jurisdiction = os.getenv("JURISDICTION", "Barclays")
    
    if iban == "PENDING-ASSIGNMENT" or account_number == "PENDING-ASSIGNMENT":
        print("⚠️  WARNING: Account number and IBAN are pending assignment by Barclays")
        print("⚠️  Registration will proceed with placeholder values")
    
    print("=" * 70)
    print("Spartan Global Barclays Account Registration (REST API)")
    print("=" * 70)
    print(f"Vault ID: {vault_id}")
    print(f"Bank: {bank_name}")
    print(f"SWIFT: {swift_code}")
    print(f"Account: {account_number}")
    print(f"IBAN: {iban}")
    print(f"Authorized Signers: {', '.join(authorized_signers)}")
    print(f"Jurisdiction: {jurisdiction}")
    print("=" * 70)
    
    token = generate_superadmin_token(jwt_secret)
    print(f"\n✓ Generated superadmin JWT token")
    
    api_url = "https://api.korenet.cloud/api/BankRegistration/register-bank-account"
    
    payload = {
        "vaultId": vault_id,
        "bankName": bank_name,
        "swiftCode": swift_code,
        "routingNumber": routing_number,
        "iban": iban,
        "accountNumber": account_number,
        "authorizedSigners": authorized_signers,
        "jurisdiction": jurisdiction
    }
    
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "X-KoreNet-Client": "bank-registration/v1.0"
    }
    
    print(f"\n→ Calling API: {api_url}")
    print(f"→ Payload: {json.dumps(payload, indent=2)}")
    
    try:
        response = requests.post(api_url, json=payload, headers=headers, timeout=30)
        
        print(f"\n← Response Status: {response.status_code}")
        print(f"← Response Body: {response.text}")
        
        if response.status_code == 200:
            result = response.json()
            if result.get("success"):
                pairing_id = result.get("pairingId", "N/A")
                print(f"\n✅ Bank account registered successfully!")
                print(f"✅ Pairing ID: {pairing_id}")
                
                save_result = {
                    "registration_timestamp": datetime.utcnow().isoformat() + "Z",
                    "registration_method": "REST API",
                    "vault_id": vault_id,
                    "bank_name": bank_name,
                    "swift_code": swift_code,
                    "account_number": account_number,
                    "iban": iban,
                    "authorized_signers": authorized_signers,
                    "jurisdiction": jurisdiction,
                    "pairing_id": pairing_id
                }
                
                output_file = "docs/kyc/spartan_global/bank_account_pairing_result.json"
                with open(output_file, 'w') as f:
                    json.dump(save_result, f, indent=2)
                print(f"✅ Result saved to: {output_file}")
                
                return True
            else:
                error = result.get("error", "Unknown error")
                print(f"\n❌ Registration failed: {error}")
                return False
        else:
            print(f"\n❌ API request failed with status {response.status_code}")
            return False
            
    except requests.exceptions.RequestException as e:
        print(f"\n❌ Failed to connect to KoreNet API: {e}")
        return False
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}")
        return False

if __name__ == "__main__":
    import sys
    success = register_bank_account_via_api()
    sys.exit(0 if success else 1)
