<<<<<<< HEAD
#!/usr/bin/env python3
"""
Test Binance Bitcoin transfer functionality
"""

import requests
import json
import jwt
import datetime
import hashlib
import hmac
import time
import os

def generate_jwt_token():
    """Generate JWT token for KoreNet API"""
    JWT_SECRET = "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade-256-Bit-Minimum-Length-Required-For-HMAC-SHA256-Algorithm-Extended-To-Meet-Security-Requirements-For-Financial-Systems-With-Additional-Entropy-And-Cryptographic-Strength-For-Real-Blockchain-Transactions-And-PACS-Processing"
    JWT_ISSUER = "korenet.cloud"
    JWT_AUDIENCE = "api.korenet.cloud"
    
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

def test_binance_bitcoin_transfer():
    """Test 27 BTC transfer using Binance integration"""
    print("₿ Testing 27 BTC Transfer via Binance Integration")
    print("=" * 60)
    
    token = generate_jwt_token()
    headers = {
        'Authorization': f'Bearer {token}',
        'Content-Type': 'application/json',
        'Accept': 'application/json'
    }
    
    transfer_payload = {
        "VaultId": "KORE-KCSA-EUR500B",
        "ToAddress": "bc1qv0f939mswqf332gy565wqs3ftsahsghmw3knyd",
        "Amount": 27.0,
        "Currency": "BTC",
        "Signers": ["Bryan", "General Benjii"]
    }
    
    print(f"Transfer Details:")
    print(f"  Amount: {transfer_payload['Amount']} BTC")
    print(f"  Destination: {transfer_payload['ToAddress']}")
    print(f"  VaultId: {transfer_payload['VaultId']}")
    print(f"  Signers: {', '.join(transfer_payload['Signers'])}")
    
    try:
        response = requests.post(
            "http://localhost:80/api/Transfer/bitcoin-transfer",
            json=transfer_payload,
            headers=headers,
            timeout=120
        )
        
        print(f"\nTransfer Response: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("✅ BITCOIN TRANSFER SUCCESSFUL!")
            print(f"Response: {json.dumps(result, indent=2)}")
            
            if "Binance" in str(result):
                print("🎉 BINANCE FALLBACK PROVIDER USED SUCCESSFULLY!")
                return True
            else:
                print("✅ Transfer successful (may have used OVEX)")
                return True
        else:
            print(f"❌ Transfer failed: {response.status_code}")
            print(f"Response: {response.text}")
            return False
            
    except Exception as e:
        print(f"❌ Transfer error: {e}")
        return False

if __name__ == "__main__":
    success = test_binance_bitcoin_transfer()
    if success:
        print("\n🎉 Binance Bitcoin transfer integration working!")
    else:
        print("\n💥 Binance Bitcoin transfer integration needs debugging")
||||||| merged common ancestors
=======
#!/usr/bin/env python3
"""
Test Binance Bitcoin transfer functionality
"""

import requests
import json
import jwt
import datetime
import hashlib
import hmac
import time
import os

def generate_jwt_token():
    """Generate JWT token for KoreNet API"""
    JWT_SECRET = os.getenv("KORENET_JWT_SECRET", "")
    JWT_ISSUER = "korenet.cloud"
    JWT_AUDIENCE = "api.korenet.cloud"
    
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

def test_binance_bitcoin_transfer():
    """Test 27 BTC transfer using Binance integration"""
    print("₿ Testing 27 BTC Transfer via Binance Integration")
    print("=" * 60)
    
    token = generate_jwt_token()
    headers = {
        'Authorization': f'Bearer {token}',
        'Content-Type': 'application/json',
        'Accept': 'application/json'
    }
    
    transfer_payload = {
        "VaultId": "KORE-KCSA-EUR500B",
        "ToAddress": "bc1qv0f939mswqf332gy565wqs3ftsahsghmw3knyd",
        "Amount": 27.0,
        "Currency": "BTC",
        "Signers": ["Bryan", "General Benjii"]
    }
    
    print(f"Transfer Details:")
    print(f"  Amount: {transfer_payload['Amount']} BTC")
    print(f"  Destination: {transfer_payload['ToAddress']}")
    print(f"  VaultId: {transfer_payload['VaultId']}")
    print(f"  Signers: {', '.join(transfer_payload['Signers'])}")
    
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
            print("✅ BITCOIN TRANSFER SUCCESSFUL!")
            print(f"Response: {json.dumps(result, indent=2)}")
            
            if "Binance" in str(result):
                print("🎉 BINANCE FALLBACK PROVIDER USED SUCCESSFULLY!")
                return True
            else:
                print("✅ Transfer successful (may have used OVEX)")
                return True
        else:
            print(f"❌ Transfer failed: {response.status_code}")
            print(f"Response: {response.text}")
            return False
            
    except Exception as e:
        print(f"❌ Transfer error: {e}")
        return False

if __name__ == "__main__":
    success = test_binance_bitcoin_transfer()
    if success:
        print("\n🎉 Binance Bitcoin transfer integration working!")
    else:
        print("\n💥 Binance Bitcoin transfer integration needs debugging")
>>>>>>> origin/main
