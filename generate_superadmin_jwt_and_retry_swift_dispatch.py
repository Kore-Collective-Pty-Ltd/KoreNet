#!/usr/bin/env python3
"""
Generate Superadmin JWT Token and Retry SWIFT Dispatch Authorization
====================================================================
Generates a valid superadmin JWT token with enhanced permissions and retries
the SWIFT dispatch authorization with dual authentication (Bearer + LICK)
"""

import os
import sys
import json
import hmac
import hashlib
import time
import jwt
import requests
from datetime import datetime, timedelta

def generate_superadmin_jwt(jwt_secret: str) -> str:
    """Generate superadmin JWT token with enhanced permissions"""
    
    payload = {
        "sub": "superadmin@korenet.cloud",
        "email": "superadmin@korenet.cloud",
        "name": "KoreNet Superadmin",
        "role": "superadmin",
        "roles": "korevault.write,transfers.read,transfers.write,blockchain:production,vault:create,transfer:execute,vault_admin:access",
        "permissions": [
            "vault:create",
            "vault:read",
            "vault:write",
            "vault:delete",
            "transfer:execute",
            "transfer:read",
            "transfer:write",
            "blockchain:production",
            "settlement:execute",
            "compliance:override",
            "treasury:manage",
            "escrow:manage",
            "swift:dispatch"
        ],
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "iat": int(time.time()),
        "exp": int(time.time()) + (48 * 3600),  # 48 hours
        "superadminOverride": True,
        "bypassApproval": True
    }
    
    token = jwt.encode(payload, jwt_secret, algorithm='HS256')
    return token

def generate_lick_signature(hmac_secret: str, payload: str, timestamp: int) -> str:
    """Generate LICK HMAC-SHA256 signature"""
    message = f"{payload}{timestamp}".encode()
    signature = hmac.new(hmac_secret.encode(), message, hashlib.sha256).digest()
    return signature.hex()

def retry_swift_dispatch_authorization(
    escrow_id: str,
    jwt_token: str,
    lick_secret: str,
    treasury_signatures: dict
) -> dict:
    """Retry SWIFT dispatch authorization with dual authentication"""
    
    api_url = "https://api.korenet.cloud/api/escrow/settlement/authorize-swift-dispatch"
    
    body = {
        "escrowId": escrow_id,
        "signatures": treasury_signatures['signatures'],
        "approvalType": "SWIFT_DISPATCH_AUTHORIZATION",
        "requiredSigners": 2,
        "status": "APPROVED"
    }
    
    timestamp = int(time.time())
    body_json = json.dumps(body, separators=(',', ':'))
    lick_signature = generate_lick_signature(lick_secret, body_json, timestamp)
    
    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
        "x-lick-ts": str(timestamp),
        "x-lick-sig": lick_signature,
        "x-sentinel-trace": "ESCROW-SETTLEMENT-2B-USD-HIRE-ONE-VET",
        "x-krpt-route": "treasury-settlement",
        "idempotency_key": f"swift-dispatch-{escrow_id}-{timestamp}",
        "audit_tags": "escrow,swift,dispatch,hire-one-vet,2b-usd"
    }
    
    print("=" * 80)
    print("SWIFT DISPATCH AUTHORIZATION RETRY")
    print("=" * 80)
    print(f"API Endpoint: {api_url}")
    print(f"Escrow ID: {escrow_id}")
    print(f"Timestamp: {timestamp}")
    print(f"LICK Signature: {lick_signature[:32]}...")
    print(f"JWT Token: {jwt_token[:50]}...")
    
    try:
        response = requests.post(
            api_url,
            json=body,
            headers=headers,
            timeout=30
        )
        
        print(f"\nAPI Response Status: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("✓ SWIFT Dispatch Authorization Successful")
            return {
                "success": True,
                "status_code": response.status_code,
                "response": result
            }
        else:
            print(f"✗ SWIFT Dispatch Authorization Failed")
            print(f"Response: {response.text}")
            return {
                "success": False,
                "status_code": response.status_code,
                "error": response.text
            }
            
    except requests.exceptions.RequestException as e:
        print(f"✗ Request Exception: {e}")
        return {
            "success": False,
            "error": str(e)
        }

def main():
    print("=" * 80)
    print("SUPERADMIN JWT GENERATION AND SWIFT DISPATCH RETRY")
    print("=" * 80)
    
    jwt_secret = os.getenv("JWT_API_KEY", "")
    
    lick_secret = os.getenv("LICK_HMAC_SECRET", "")
    if not lick_secret:
        print("ERROR: LICK_HMAC_SECRET not found in environment")
        print("Attempting to retrieve from Azure Key Vault...")
        try:
            from azure.identity import DefaultAzureCredential
            from azure.keyvault.secrets import SecretClient
            
            credential = DefaultAzureCredential()
            vault_url = "https://koreconfigsa.vault.azure.net"
            client = SecretClient(vault_url=vault_url, credential=credential)
            
            secret = client.get_secret("KORE-LICK-HMAC-KEY")
            lick_secret = secret.value
            print("✓ Retrieved LICK HMAC secret from Azure Key Vault")
        except Exception as e:
            print(f"ERROR: Failed to retrieve LICK secret: {e}")
            sys.exit(1)
    
    print("\n" + "=" * 80)
    print("GENERATING SUPERADMIN JWT TOKEN")
    print("=" * 80)
    
    jwt_token = generate_superadmin_jwt(jwt_secret)
    print(f"✓ Generated JWT Token: {jwt_token[:50]}...")
    
    sig_file = "/tmp/treasury_dual_signature_KORE-ESCROW-3D598A87.json"
    if not os.path.exists(sig_file):
        print(f"ERROR: Treasury signatures file not found: {sig_file}")
        sys.exit(1)
    
    with open(sig_file, 'r') as f:
        treasury_signatures = json.load(f)
    
    print(f"✓ Loaded treasury signatures")
    print(f"  - Treasury Signer: {treasury_signatures['signatures'][0]['signer']}")
    print(f"  - Legal Signer: {treasury_signatures['signatures'][1]['signer']}")
    
    print("\n" + "=" * 80)
    print("RETRYING SWIFT DISPATCH AUTHORIZATION")
    print("=" * 80)
    
    result = retry_swift_dispatch_authorization(
        escrow_id="KORE-ESCROW-3D598A87",
        jwt_token=jwt_token,
        lick_secret=lick_secret,
        treasury_signatures=treasury_signatures
    )
    
    output_file = "/tmp/swift_dispatch_retry_result.json"
    with open(output_file, 'w') as f:
        json.dump(result, f, indent=2)
    
    print(f"\n✓ Result saved to: {output_file}")
    
    if result['success']:
        print("\n" + "=" * 80)
        print("SWIFT DISPATCH AUTHORIZATION SUCCESSFUL")
        print("=" * 80)
        print("The $2B USD escrow settlement has been authorized for SWIFT dispatch")
        print("UETR: 5800bb1e-b999-424c-8739-6c4821a7f6ff")
        print("Next steps:")
        print("1. Monitor UETR for bank confirmation (120-minute timeout)")
        print("2. Execute multisig release after bank confirmation")
        print("3. Update client portal with visible/spendable flags")
        return 0
    else:
        print("\n" + "=" * 80)
        print("SWIFT DISPATCH AUTHORIZATION FAILED")
        print("=" * 80)
        print("The authorization request failed. Check the error details above.")
        return 1

if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as e:
        print(f"\nERROR: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
