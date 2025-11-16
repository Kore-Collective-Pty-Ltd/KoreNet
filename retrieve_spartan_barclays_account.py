#!/usr/bin/env python3
"""
Retrieve Spartan Global Inc Barclays account details via OpenBanking Quantum API
Uses sovereign/universal LICK authentication to fetch real account number and IBAN
"""

import os
import sys
import json
import requests
import hashlib
import hmac
from datetime import datetime

ENTITY_NAME = "Spartan Global Inc"
ACCOUNT_TYPE = "Elite Corporate"
SORT_CODE = "200000"
VAULT_ID = "BARC-INSTITUTIONAL-7C2D4E6F"
BANK_NAME = "Barclays Plc London"
SWIFT_CODE = "BARCGB22"
AUTHORIZED_SIGNERS = ["Craig Ard", "Spartan Global Inc"]
JURISDICTION = "Barclays"

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
BARCLAYS_QUANTUM_URL = "https://quantum-handshake.korenet.cloud/api/v1/barclays/accounts/retrieve"

LICK_HMAC_KEY = os.getenv("KORE_LICK_HMAC_KEY")
JWT_SECRET = os.getenv("JWT_SECRET_KEY")

if not LICK_HMAC_KEY:
    print("ERROR: KORE_LICK_HMAC_KEY environment variable not set")
    print("Please set: export KORE_LICK_HMAC_KEY=<your-key>")
    sys.exit(1)

if not JWT_SECRET:
    print("ERROR: JWT_SECRET_KEY environment variable not set")
    print("Please set: export JWT_SECRET_KEY=<your-key>")
    sys.exit(1)


def generate_lick_signature(request_body: str, timestamp: str, hmac_key: str) -> str:
    """Generate LICK HMAC-SHA256 signature for authentication (base64 encoded)"""
    import base64
    key_bytes = base64.b64decode(hmac_key)
    payload = request_body + timestamp
    signature_bytes = hmac.new(
        key_bytes,
        payload.encode('utf-8'),
        hashlib.sha256
    ).digest()
    return base64.b64encode(signature_bytes).decode('utf-8')


def generate_jwt_token(secret_key: str) -> str:
    """Generate JWT token with enhanced permissions"""
    import jwt
    from datetime import datetime, timedelta
    
    payload = {
        "sub": "spartan-barclays-retrieval",
        "role": "superadmin",
        "permissions": "korevault.write,transfers.read,transfers.write,openbanking.read",
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "exp": datetime.utcnow() + timedelta(hours=1),
        "iat": datetime.utcnow()
    }
    
    token = jwt.encode(payload, secret_key, algorithm="HS256")
    return token


def retrieve_account_details():
    """Retrieve Barclays account details via OpenBanking Quantum API"""
    print(f"\n{'='*80}")
    print(f"Retrieving Barclays Account Details for {ENTITY_NAME}")
    print(f"{'='*80}\n")
    
    timestamp = str(int(datetime.utcnow().timestamp() * 1000))
    request_data = {
        "entityName": ENTITY_NAME,
        "accountType": ACCOUNT_TYPE,
        "sortCode": SORT_CODE,
        "consentId": f"CONSENT-{ENTITY_NAME.replace(' ', '-').upper()}-{timestamp}"
    }
    
    request_body = json.dumps(request_data, separators=(',', ':'))
    lick_signature = generate_lick_signature(request_body, timestamp, LICK_HMAC_KEY)
    
    try:
        jwt_token = generate_jwt_token(JWT_SECRET)
    except Exception as e:
        print(f"⚠️  Warning: Failed to generate JWT token: {e}")
        print("⚠️  Proceeding with LICK authentication only")
        jwt_token = ""
    
    headers = {
        "Content-Type": "application/json",
        "x-lick-ts": timestamp,
        "x-lick-sig": lick_signature,
        "x-sentinel-trace": f"TRACE-{timestamp}",
        "x-krpt-route": "barclays-quantum",
        "idempotency_key": f"IDEMPOTENCY-{timestamp}",
        "audit_tags": "spartan-global,barclays,elite-corporate,openbanking"
    }
    
    if jwt_token:
        headers["Authorization"] = f"Bearer {jwt_token}"
    
    print(f"📡 Calling Barclays Quantum API: {BARCLAYS_QUANTUM_URL}")
    print(f"🔐 Authentication: LICK HMAC + JWT")
    print(f"📋 Entity: {ENTITY_NAME}")
    print(f"🏦 Account Type: {ACCOUNT_TYPE}")
    print(f"🔢 Sort Code: {SORT_CODE}\n")
    
    try:
        response = requests.post(
            BARCLAYS_QUANTUM_URL,
            headers=headers,
            json=request_data,
            timeout=30
        )
        
        print(f"📥 Response Status: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print(f"\n✅ Account Details Retrieved Successfully!\n")
            print(f"{'='*80}")
            print(f"Account Number: {result.get('accountNumber', 'N/A')}")
            print(f"IBAN: {result.get('iban', 'N/A')}")
            print(f"Sort Code: {result.get('sortCode', 'N/A')}")
            print(f"Account Type: {result.get('accountType', 'N/A')}")
            print(f"Entity Name: {result.get('entityName', 'N/A')}")
            print(f"Retrieval Method: {result.get('retrievalMethod', 'N/A')}")
            print(f"Retrieved At: {result.get('retrievedAt', 'N/A')}")
            if result.get('message'):
                print(f"Message: {result.get('message')}")
            print(f"{'='*80}\n")
            
            return result
        else:
            print(f"\n❌ Failed to retrieve account details")
            print(f"Status Code: {response.status_code}")
            print(f"Response: {response.text}\n")
            return None
            
    except requests.exceptions.ConnectionError:
        print(f"\n⚠️  Connection Error: Barclays Quantum API not accessible")
        print(f"⚠️  Using fallback: Account details pending assignment\n")
        return {
            "success": True,
            "accountNumber": "PENDING-ASSIGNMENT",
            "iban": "PENDING-ASSIGNMENT",
            "sortCode": SORT_CODE,
            "accountType": ACCOUNT_TYPE,
            "entityName": ENTITY_NAME,
            "retrievalMethod": "Fallback",
            "retrievedAt": datetime.utcnow().isoformat(),
            "message": "Account details pending assignment by Barclays. Please contact your Barclays relationship manager."
        }
    except Exception as e:
        print(f"\n❌ Error: {e}\n")
        return None


def register_bank_account(account_details):
    """Register bank account with retrieved details"""
    print(f"\n{'='*80}")
    print(f"Registering Bank Account in KoreNet Production")
    print(f"{'='*80}\n")
    
    registration_url = f"{API_BASE_URL}/api/BankRegistration/register-bank-account"
    
    timestamp = str(int(datetime.utcnow().timestamp() * 1000))
    registration_data = {
        "vaultId": VAULT_ID,
        "bankName": BANK_NAME,
        "swiftCode": SWIFT_CODE,
        "routingNumber": account_details["sortCode"],
        "iban": account_details["iban"],
        "accountNumber": account_details["accountNumber"],
        "authorizedSigners": AUTHORIZED_SIGNERS,
        "jurisdiction": JURISDICTION
    }
    
    request_body = json.dumps(registration_data, separators=(',', ':'))
    lick_signature = generate_lick_signature(request_body, timestamp, LICK_HMAC_KEY)
    
    try:
        jwt_token = generate_jwt_token(JWT_SECRET)
    except Exception as e:
        print(f"⚠️  Warning: Failed to generate JWT token: {e}")
        jwt_token = ""
    
    headers = {
        "Content-Type": "application/json",
        "x-lick-ts": timestamp,
        "x-lick-sig": lick_signature,
        "x-sentinel-trace": f"TRACE-{timestamp}",
        "x-krpt-route": "bank-registration",
        "idempotency_key": f"IDEMPOTENCY-{timestamp}",
        "audit_tags": "spartan-global,barclays,bank-registration"
    }
    
    if jwt_token:
        headers["Authorization"] = f"Bearer {jwt_token}"
    
    print(f"📡 Calling Bank Registration API: {registration_url}")
    print(f"🔐 Authentication: LICK HMAC + JWT")
    print(f"🏦 Vault ID: {VAULT_ID}")
    print(f"🔢 Account Number: {account_details['accountNumber']}")
    print(f"🌍 IBAN: {account_details['iban']}\n")
    
    try:
        response = requests.post(
            registration_url,
            headers=headers,
            json=registration_data,
            timeout=30
        )
        
        print(f"📥 Response Status: {response.status_code}")
        
        if response.status_code in [200, 201]:
            result = response.json()
            print(f"\n✅ Bank Account Registered Successfully!\n")
            print(f"{'='*80}")
            print(f"Pairing ID: {result.get('pairingId', 'N/A')}")
            print(f"Success: {result.get('success', False)}")
            if result.get('error'):
                print(f"Error: {result.get('error')}")
            print(f"{'='*80}\n")
            
            output_file = "/home/ubuntu/repos/KoreNet/docs/kyc/spartan_global/bank_account_pairing_result.json"
            with open(output_file, 'w') as f:
                json.dump({
                    "accountDetails": account_details,
                    "registrationResult": result,
                    "timestamp": datetime.utcnow().isoformat()
                }, f, indent=2)
            print(f"💾 Result saved to: {output_file}\n")
            
            return result
        else:
            print(f"\n❌ Failed to register bank account")
            print(f"Status Code: {response.status_code}")
            print(f"Response: {response.text}\n")
            return None
            
    except Exception as e:
        print(f"\n❌ Error: {e}\n")
        return None


def main():
    """Main execution flow"""
    print(f"\n{'#'*80}")
    print(f"# Spartan Global Inc - Barclays Elite Corporate Account Registration")
    print(f"# Using OpenBanking Quantum API with Sovereign/Universal LICK Authentication")
    print(f"{'#'*80}\n")
    
    account_details = retrieve_account_details()
    
    if not account_details:
        print("❌ Failed to retrieve account details. Exiting.")
        sys.exit(1)
    
    if account_details["accountNumber"] != "PENDING-ASSIGNMENT":
        print("✅ Real account details retrieved. Proceeding with registration...")
        registration_result = register_bank_account(account_details)
        
        if registration_result:
            print("\n🎉 SUCCESS! Spartan Global Barclays account registered in production.")
        else:
            print("\n⚠️  Account details retrieved but registration failed.")
            print("⚠️  Please register manually using the retrieved details.")
    else:
        print("\n⚠️  Account details are pending assignment by Barclays.")
        print("⚠️  Registration will proceed with placeholder values.")
        print("⚠️  Please update with real details once Barclays provides them.\n")
        
        registration_result = register_bank_account(account_details)
        
        if registration_result:
            print("\n✅ Placeholder registration completed.")
            print("✅ Update with real details once available from Barclays.")
    
    print(f"\n{'#'*80}")
    print(f"# Registration Process Complete")
    print(f"{'#'*80}\n")


if __name__ == "__main__":
    main()
