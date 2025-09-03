#!/usr/bin/env python3
"""
Test complete user onboarding workflow with signature generation
"""

import requests
import json
import jwt
import base64
from datetime import datetime, timedelta, timezone

def generate_admin_jwt():
    """Generate admin JWT for approval operations"""
    import os
    jwt_secret_b64 = os.getenv('JWT_SECRET')
    if not jwt_secret_b64:
        raise ValueError("JWT_SECRET environment variable is required for testing")
    
    try:
        jwt_secret = base64.b64decode(jwt_secret_b64)
    except:
        jwt_secret = jwt_secret_b64.encode('utf-8')
    
    payload = {
        "sub": "admin-user",
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "exp": int((datetime.now(timezone.utc) + timedelta(hours=1)).timestamp()),
        "iat": int(datetime.now(timezone.utc).timestamp()),
        "name": "Admin User",
        "role": "admin",
        "permissions": ["user_approval", "vault_access"]
    }
    
    return jwt.encode(payload, jwt_secret, algorithm="HS256")

def generate_user_jwt(user_id, username):
    """Generate user JWT for signing operations"""
    import os
    jwt_secret_b64 = os.getenv('JWT_SECRET')
    if not jwt_secret_b64:
        raise ValueError("JWT_SECRET environment variable is required for testing")
    
    try:
        jwt_secret = base64.b64decode(jwt_secret_b64)
    except:
        jwt_secret = jwt_secret_b64.encode('utf-8')
    
    payload = {
        "sub": user_id,
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "exp": int((datetime.now(timezone.utc) + timedelta(hours=1)).timestamp()),
        "iat": int(datetime.now(timezone.utc).timestamp()),
        "name": username,
        "role": "vip_user",
        "vault_access": ["kcsa"]
    }
    
    return jwt.encode(payload, jwt_secret, algorithm="HS256")

def test_complete_onboarding_workflow():
    """Test the complete user onboarding and signature generation workflow"""
    print("🚀 Testing Complete User Onboarding Workflow")
    print("=" * 60)
    
    import os
    base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
    if os.getenv("ENVIRONMENT") == "development":
        base_url = "http://localhost:8081/api"
    
    print("\n📝 Step 1: Register VIP User")
    registration_response = requests.post(
        f"{base_url}/api/onboarding/register",
        json={
            "preferredName": "Bryan Maiden",
            "email": "bmaiden@gdcbs.org",
            "userType": "vip",
            "requestedVaultAccess": ["kcsa"]
        },
        headers={"Content-Type": "application/json"}
    )
    
    print(f"Registration Status: {registration_response.status_code}")
    if registration_response.status_code == 200:
        reg_data = registration_response.json()
        print(f"✅ User registered: {reg_data.get('username')}")
        print(f"User ID: {reg_data.get('userId')}")
        print(f"Requires Approval: {reg_data.get('requiresApproval')}")
        
        user_id = reg_data.get('userId')
        username = reg_data.get('username')
        
        print("\n👨‍💼 Step 2: Admin Approval")
        admin_jwt = generate_admin_jwt()
        approval_response = requests.post(
            f"{base_url}/api/onboarding/approve-user",
            json={
                "userId": user_id,
                "approvedVaultAccess": ["kcsa"]
            },
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {admin_jwt}"
            }
        )
        
        print(f"Approval Status: {approval_response.status_code}")
        if approval_response.status_code == 200:
            print("✅ User approved for KCSA vault access")
            
            print("\n🔐 Step 3: Generate Signing Certificate")
            user_jwt = generate_user_jwt(user_id, username)
            cert_response = requests.post(
                f"{base_url}/api/onboarding/generate-signing-certificate",
                json={
                    "operations": ["crypto_withdrawal", "vault_transfer"],
                    "validityMinutes": 15
                },
                headers={
                    "Content-Type": "application/json",
                    "Authorization": f"Bearer {user_jwt}"
                }
            )
            
            print(f"Certificate Status: {cert_response.status_code}")
            if cert_response.status_code == 200:
                cert_data = cert_response.json()
                print(f"✅ Certificate generated: {cert_data.get('certificateId')}")
                print(f"Valid until: {cert_data.get('validUntil')}")
                
                print("\n✍️ Step 4: Sign Transfer Payload")
                transfer_payload = {
                    "fromVaultId": "12345678-1234-5678-9abc-123456789012",
                    "toAddress": "0x681Fe3b722Ae6E85971b6a8C1a96Ce60A579A9a5",
                    "amount": 1000.0,
                    "currency": "USDT",
                    "transferType": "crypto_withdrawal",
                    "timestamp": datetime.now(timezone.utc).isoformat()
                }
                
                sign_response = requests.post(
                    f"{base_url}/api/onboarding/sign-payload",
                    json={
                        "payload": json.dumps(transfer_payload, sort_keys=True),
                        "algorithm": "ECDSA-SHA256"
                    },
                    headers={
                        "Content-Type": "application/json",
                        "Authorization": f"Bearer {user_jwt}"
                    }
                )
                
                print(f"Signing Status: {sign_response.status_code}")
                if sign_response.status_code == 200:
                    sign_data = sign_response.json()
                    print(f"✅ Payload signed: {sign_data.get('signatureId')}")
                    print(f"Signature: {sign_data.get('signature')[:50]}...")
                    
                    print("\n💰 Step 5: Test USDT Transfer with Generated Signature")
                    transfer_request = {
                        "request": {
                            **transfer_payload,
                            "signers": [username],
                            "signatures": [
                                {
                                    "signer": username,
                                    "signature": sign_data.get('signature'),
                                    "publicKey": sign_data.get('publicKey'),
                                    "algorithm": "ECDSA-SHA256",
                                    "timestamp": datetime.now(timezone.utc).isoformat()
                                }
                            ]
                        }
                    }
                    
                    transfer_response = requests.post(
                        f"{base_url}/api/transfer/crypto-transfer",
                        json=transfer_request,
                        headers={
                            "Content-Type": "application/json",
                            "Authorization": f"Bearer {user_jwt}"
                        }
                    )
                    
                    print(f"Transfer Status: {transfer_response.status_code}")
                    if transfer_response.status_code == 200:
                        transfer_data = transfer_response.json()
                        print(f"✅ Transfer successful: {transfer_data.get('transferId')}")
                        print(f"Blockchain TX: {transfer_data.get('blockchainTxId', 'Pending')}")
                        return True
                    else:
                        print(f"❌ Transfer failed: {transfer_response.text}")
                else:
                    print(f"❌ Signing failed: {sign_response.text}")
            else:
                print(f"❌ Certificate generation failed: {cert_response.text}")
        else:
            print(f"❌ Approval failed: {approval_response.text}")
    else:
        print(f"❌ Registration failed: {registration_response.text}")
    
    return False

def test_standard_user_registration():
    """Test standard user registration with @korenet.cloud domain"""
    print("\n🌐 Testing Standard User Registration (@korenet.cloud)")
    print("=" * 60)
    
    import os
    base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
    if os.getenv("ENVIRONMENT") == "development":
        base_url = "http://localhost:8081/api"
    
    registration_response = requests.post(
        f"{base_url}/api/onboarding/register",
        json={
            "preferredName": "John Smith",
            "email": "john.smith@example.com",
            "userType": "standard",
            "requestedVaultAccess": []
        },
        headers={"Content-Type": "application/json"}
    )
    
    print(f"Registration Status: {registration_response.status_code}")
    if registration_response.status_code == 200:
        reg_data = registration_response.json()
        print(f"✅ Standard user registered: {reg_data.get('username')}")
        print(f"Domain: {reg_data.get('username').split('@')[1] if '@' in reg_data.get('username', '') else 'N/A'}")
        print(f"Auto-approved: {not reg_data.get('requiresApproval', True)}")
        return True
    else:
        print(f"❌ Standard registration failed: {registration_response.text}")
    
    return False

if __name__ == "__main__":
    print("🔐 KoreNet User Onboarding System Test")
    print("=" * 60)
    
    vip_success = test_complete_onboarding_workflow()
    
    standard_success = test_standard_user_registration()
    
    print("\n📊 Test Results Summary")
    print("=" * 60)
    print(f"VIP User Workflow: {'✅ PASSED' if vip_success else '❌ FAILED'}")
    print(f"Standard User Registration: {'✅ PASSED' if standard_success else '❌ FAILED'}")
    
    if vip_success and standard_success:
        print("\n🎉 All onboarding tests passed! System is ready for production.")
    else:
        print("\n⚠️ Some tests failed. Check the logs above for details.")
    
    exit(0 if (vip_success and standard_success) else 1)
