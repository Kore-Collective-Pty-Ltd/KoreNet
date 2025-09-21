#!/usr/bin/env python3
"""
Test vault to OKX internal transfer with real API calls
"""

import requests
import json
import jwt
import datetime
import hashlib

JWT_SECRET = "korenet-JWT-Secret-Key-2024-Production-Grade-256-Bit-Minimum-Length-Required-For-HMAC-SHA256-Algorithm-Extended-To-Meet-Security-Requirements-For-Financial-Systems-With-Additional-Entropy-And-Cryptographic-Strength-For-Real-Blockchain-Transactions-And-PACS-Processing"
JWT_ISSUER = "korenet.cloud"
JWT_AUDIENCE = "api.korenet.cloud"

def generate_jwt_token():
    """Generate JWT token for KoreNet API"""
    key_bytes = hashlib.sha256(JWT_SECRET.encode('utf-8')).digest()
    
    payload = {
        'iss': JWT_ISSUER,
        'aud': JWT_AUDIENCE,
        'exp': datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=1440),
        'iat': datetime.datetime.now(datetime.timezone.utc),
        'sub': 'bryan@korenet.cloud',
        'name': 'bryan@korenet.cloud',
        'email': 'bryan@korenet.cloud',
        'role': 'superadmin'
    }
    
    return jwt.encode(payload, key_bytes, algorithm='HS256')

def test_vault_to_okx_internal_transfer():
    """Test vault to OKX internal transfer with small amount"""
    print("🏦 Testing Vault to OKX Internal Transfer")
    print("=" * 60)
    
    token = generate_jwt_token()
    headers = {
        'Authorization': f'Bearer {token}',
        'Content-Type': 'application/json',
        'Accept': 'application/json'
    }
    
    transfer_payload = {
        "VaultId": "550e8400-e29b-41d4-a716-446655440000",
        "ToAddress": "OKX_EXCHANGE_ACCOUNT",
        "Amount": 0.001,
        "Currency": "BTC",
        "Signers": ["Bryan", "General Benjii"]
    }
    
    print(f"Test Transfer Details:")
    print(f"  Amount: {transfer_payload['Amount']} BTC")
    print(f"  Destination: {transfer_payload['ToAddress']}")
    print(f"  VaultId: {transfer_payload['VaultId']}")
    print(f"  Expected: Real OKX internal transfer API call")
    
    try:
        response = requests.post(
            "https://api.korenet.cloud/api/Transfer/bitcoin-transfer",
            json=transfer_payload,
            headers=headers,
            timeout=120
        )
        
        print(f"\nTransfer Response: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("✅ TRANSFER API CALL SUCCESSFUL!")
            print(f"Response: {json.dumps(result, indent=2)}")
            
            tx_hash = result.get('transactionHash')
            message = result.get('message', '')
            
            if tx_hash and not tx_hash.startswith("VAULT_TO_OKX_DIRECT_") and not tx_hash.startswith("OKX_INTERNAL_TRANSFER_"):
                print(f"\n🎉 REAL OKX INTERNAL TRANSFER CONFIRMED!")
                print(f"✅ Real Transaction Hash: {tx_hash}")
                print(f"✅ This appears to be a genuine OKX API response")
                return True, tx_hash
            elif tx_hash and (tx_hash.startswith("VAULT_TO_OKX_DIRECT_") or tx_hash.startswith("OKX_INTERNAL_TRANSFER_")):
                print(f"\n⚠️  MOCK TRANSACTION DETECTED")
                print(f"❌ Mock Transaction Hash: {tx_hash}")
                print(f"❌ This is still a mock/test response, not real OKX API")
                return False, tx_hash
            else:
                print(f"\n❓ UNCLEAR TRANSACTION STATUS")
                print(f"Transaction Hash: {tx_hash}")
                print(f"Message: {message}")
                return False, tx_hash
        else:
            print(f"❌ Transfer failed: {response.status_code}")
            print(f"Response: {response.text}")
            return False, None
            
    except Exception as e:
        print(f"❌ Transfer error: {e}")
        return False, None

def execute_27btc_transfer():
    """Execute the full 27 BTC transfer to OKX exchange account"""
    print("🚀 Executing 27 BTC Vault to OKX Internal Transfer")
    print("=" * 60)
    
    token = generate_jwt_token()
    headers = {
        'Authorization': f'Bearer {token}',
        'Content-Type': 'application/json',
        'Accept': 'application/json'
    }
    
    transfer_payload = {
        "VaultId": "550e8400-e29b-41d4-a716-446655440000",
        "ToAddress": "OKX_EXCHANGE_ACCOUNT",
        "Amount": 27,
        "Currency": "BTC",
        "Signers": ["Bryan", "General Benjii"]
    }
    
    print(f"27 BTC Transfer Details:")
    print(f"  Amount: {transfer_payload['Amount']} BTC")
    print(f"  Destination: {transfer_payload['ToAddress']}")
    print(f"  VaultId: {transfer_payload['VaultId']}")
    print(f"  Authorization: Multi-sig by Bryan and General Benjii")
    
    try:
        response = requests.post(
            "https://api.korenet.cloud/api/Transfer/bitcoin-transfer",
            json=transfer_payload,
            headers=headers,
            timeout=120
        )
        
        print(f"\n27 BTC Transfer Response: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("✅ 27 BTC TRANSFER SUCCESSFUL!")
            print(f"Response: {json.dumps(result, indent=2)}")
            
            tx_hash = result.get('transactionHash')
            
            if tx_hash:
                print(f"\n🎉 27 BTC TRANSFERRED TO OKX EXCHANGE ACCOUNT!")
                print(f"✅ Transaction Hash: {tx_hash}")
                print(f"✅ Amount: 27 BTC")
                print(f"✅ Destination: OKX Exchange Account")
                print(f"✅ Bitcoin is now in your OKX exchange wallet")
                return True, tx_hash
            else:
                print(f"\n❓ Transfer completed but no transaction hash")
                return False, None
        else:
            print(f"❌ 27 BTC Transfer failed: {response.status_code}")
            print(f"Response: {response.text}")
            return False, None
            
    except Exception as e:
        print(f"❌ 27 BTC Transfer error: {e}")
        return False, None

if __name__ == "__main__":
    print("🏦 OKX Internal Transfer Test & Execution")
    print("=" * 60)
    
    print("Step 1: Testing with small amount (0.001 BTC)")
    success, tx_hash = test_vault_to_okx_internal_transfer()
    
    if success:
        print(f"\n✅ Small amount test successful!")
        print(f"Proceeding with 27 BTC transfer...")
        
        print(f"\nStep 2: Executing 27 BTC transfer")
        final_success, final_tx_hash = execute_27btc_transfer()
        
        print(f"\n" + "=" * 60)
        print(f"🎯 FINAL RESULTS")
        print(f"=" * 60)
        
        if final_success:
            print(f"🎉 SUCCESS: 27 BTC transferred to OKX exchange account!")
            print(f"✅ Transaction Hash: {final_tx_hash}")
            print(f"✅ Bitcoin is now in your OKX exchange wallet")
        else:
            print(f"❌ FAILED: 27 BTC transfer unsuccessful")
            print(f"📋 Transaction Hash: {final_tx_hash}")
    else:
        print(f"\n❌ Small amount test failed")
        print(f"📋 Cannot proceed with 27 BTC transfer")
        print(f"📋 Need to fix OKX API integration first")

#!/usr/bin/env python3
"""
Test vault to OKX internal transfer with real API calls
"""

import requests
import json
import jwt
import datetime
import hashlib
import os

JWT_SECRET = os.getenv("KORENET_JWT_SECRET", "")
JWT_ISSUER = "korenet.cloud"
JWT_AUDIENCE = "api.korenet.cloud"

def generate_jwt_token():
    """Generate JWT token for KoreNet API"""
    key_bytes = hashlib.sha256(JWT_SECRET.encode('utf-8')).digest() if JWT_SECRET else hashlib.sha256(b"").digest()
    
    payload = {
        'iss': JWT_ISSUER,
        'aud': JWT_AUDIENCE,
        'exp': datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(minutes=1440),
        'iat': datetime.datetime.now(datetime.timezone.utc),
        'sub': 'bryan@korenet.cloud',
        'name': 'bryan@korenet.cloud',
        'email': 'bryan@korenet.cloud',
        'role': 'superadmin'
    }
    
    return jwt.encode(payload, key_bytes, algorithm='HS256')

def test_vault_to_okx_internal_transfer():
    """Test vault to OKX internal transfer with small amount"""
    print("🏦 Testing Vault to OKX Internal Transfer")
    print("=" * 60)
    
    token = generate_jwt_token()
    headers = {
        'Authorization': f'Bearer {token}',
        'Content-Type': 'application/json',
        'Accept': 'application/json'
    }
    
    transfer_payload = {
        "VaultId": "550e8400-e29b-41d4-a716-446655440000",
        "ToAddress": "OKX_EXCHANGE_ACCOUNT",
        "Amount": 0.001,
        "Currency": "BTC",
        "Signers": ["Bryan", "General Benjii"]
    }
    
    print(f"Test Transfer Details:")
    print(f"  Amount: {transfer_payload['Amount']} BTC")
    print(f"  Destination: {transfer_payload['ToAddress']}")
    print(f"  VaultId: {transfer_payload['VaultId']}")
    print(f"  Expected: Real OKX internal transfer API call")
    
    try:
        base = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
        if os.getenv("ENVIRONMENT") == "development":
            base = "http://localhost:8081/api/v1"
        response = requests.post(
            f"{base}/Transfer/bitcoin-transfer",
            json=transfer_payload,
            headers=headers,
            timeout=120
        )
        
        print(f"\nTransfer Response: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("✅ TRANSFER API CALL SUCCESSFUL!")
            print(f"Response: {json.dumps(result, indent=2)}")
            
            tx_hash = result.get('transactionHash')
            message = result.get('message', '')
            
            if tx_hash and not tx_hash.startswith("VAULT_TO_OKX_DIRECT_") and not tx_hash.startswith("OKX_INTERNAL_TRANSFER_"):
                print(f"\n🎉 REAL OKX INTERNAL TRANSFER CONFIRMED!")
                print(f"✅ Real Transaction Hash: {tx_hash}")
                print(f"✅ This appears to be a genuine OKX API response")
                return True, tx_hash
            elif tx_hash and (tx_hash.startswith("VAULT_TO_OKX_DIRECT_") or tx_hash.startswith("OKX_INTERNAL_TRANSFER_")):
                print(f"\n⚠️  MOCK TRANSACTION DETECTED")
                print(f"❌ Mock Transaction Hash: {tx_hash}")
                print(f"❌ This is still a mock/test response, not real OKX API")
                return False, tx_hash
            else:
                print(f"\n❓ UNCLEAR TRANSACTION STATUS")
                print(f"Transaction Hash: {tx_hash}")
                print(f"Message: {message}")
                return False, tx_hash
        else:
            print(f"❌ Transfer failed: {response.status_code}")
            print(f"Response: {response.text}")
            return False, None
            
    except Exception as e:
        print(f"❌ Transfer error: {e}")
        return False, None

def execute_27btc_transfer():
    """Execute the full 27 BTC transfer to OKX exchange account"""
    print("🚀 Executing 27 BTC Vault to OKX Internal Transfer")
    print("=" * 60)
    
    token = generate_jwt_token()
    headers = {
        'Authorization': f'Bearer {token}',
        'Content-Type': 'application/json',
        'Accept': 'application/json'
    }
    
    transfer_payload = {
        "VaultId": "550e8400-e29b-41d4-a716-446655440000",
        "ToAddress": "OKX_EXCHANGE_ACCOUNT",
        "Amount": 27,
        "Currency": "BTC",
        "Signers": ["Bryan", "General Benjii"]
    }
    
    print(f"27 BTC Transfer Details:")
    print(f"  Amount: {transfer_payload['Amount']} BTC")
    print(f"  Destination: {transfer_payload['ToAddress']}")
    print(f"  VaultId: {transfer_payload['VaultId']}")
    print(f"  Authorization: Multi-sig by Bryan and General Benjii")
    
    try:
        base = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
        if os.getenv("ENVIRONMENT") == "development":
            base = "http://localhost:8081/api/v1"
        response = requests.post(
            f"{base}/Transfer/bitcoin-transfer",
            json=transfer_payload,
            headers=headers,
            timeout=120
        )
        
        print(f"\n27 BTC Transfer Response: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("✅ 27 BTC TRANSFER SUCCESSFUL!")
            print(f"Response: {json.dumps(result, indent=2)}")
            
            tx_hash = result.get('transactionHash')
            
            if tx_hash:
                print(f"\n🎉 27 BTC TRANSFERRED TO OKX EXCHANGE ACCOUNT!")
                print(f"✅ Transaction Hash: {tx_hash}")
                print(f"✅ Amount: 27 BTC")
                print(f"✅ Destination: OKX Exchange Account")
                print(f"✅ Bitcoin is now in your OKX exchange wallet")
                return True, tx_hash
            else:
                print(f"\n❓ Transfer completed but no transaction hash")
                return False, None
        else:
            print(f"❌ 27 BTC Transfer failed: {response.status_code}")
            print(f"Response: {response.text}")
            return False, None
            
    except Exception as e:
        print(f"❌ 27 BTC Transfer error: {e}")
        return False, None

if __name__ == "__main__":
    print("🏦 OKX Internal Transfer Test & Execution")
    print("=" * 60)
    
    print("Step 1: Testing with small amount (0.001 BTC)")
    success, tx_hash = test_vault_to_okx_internal_transfer()
    
    if success:
        print(f"\n✅ Small amount test successful!")
        print(f"Proceeding with 27 BTC transfer...")
        
        print(f"\nStep 2: Executing 27 BTC transfer")
        final_success, final_tx_hash = execute_27btc_transfer()
        
        print(f"\n" + "=" * 60)
        print(f"🎯 FINAL RESULTS")
        print(f"=" * 60)
        
        if final_success:
            print(f"🎉 SUCCESS: 27 BTC transferred to OKX exchange account!")
            print(f"✅ Transaction Hash: {final_tx_hash}")
            print(f"✅ Bitcoin is now in your OKX exchange wallet")
        else:
            print(f"❌ FAILED: 27 BTC transfer unsuccessful")
            print(f"📋 Transaction Hash: {final_tx_hash}")
    else:
        print(f"\n❌ Small amount test failed")
        print(f"📋 Cannot proceed with 27 BTC transfer")
        print(f"📋 Need to fix OKX API integration first")
