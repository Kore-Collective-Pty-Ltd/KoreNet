<<<<<<< HEAD
#!/usr/bin/env python3
"""
Execute OKX BTC purchase followed by internal account transfer for 27 BTC
"""

import requests
import json
import jwt
import datetime
import hashlib
import uuid
import time

JWT_SECRET = "korenet-JWT-Secret-Key-2024-Production-Grade-256-Bit-Minimum-Length-Required-For-HMAC-SHA256-Algorithm-Extended-To-Meet-Security-Requirements-For-Financial-Systems-With-Additional-Entropy-And-Cryptographic-Strength-For-Real-Blockchain-Transactions-And-PACS-Processing"
JWT_ISSUER = "korenet.cloud"
JWT_AUDIENCE = "api.korenet.cloud"

def generate_production_jwt_token() -> str:
    """Generate production JWT token"""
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

def purchase_btc_on_okx(amount_btc: float):
    """Purchase Bitcoin on OKX using vault authorization"""
    print(f"💰 Purchasing {amount_btc} BTC on OKX")
    print("=" * 50)
    
    token = generate_production_jwt_token()
    headers = {
        'Authorization': f'Bearer {token}',
        'Content-Type': 'application/json',
        'Accept': 'application/json'
    }
    
    purchase_payload = {
        "vault_id": "KORE-KCSA-EUR500B",
        "amount_btc": amount_btc,
        "authorized_signers": ["General Benjii", "BW Maiden"]
    }
    
    try:
        print(f"🚀 Executing vault BTC purchase...")
        response = requests.post(
            "https://api.korenet.cloud/api/Vault/btc-purchase",
            json=purchase_payload,
            headers=headers,
            timeout=120
        )
        
        print(f"Purchase Response: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("✅ BTC PURCHASE SUCCESSFUL!")
            print(f"Response: {json.dumps(result, indent=2)}")
            return True, result
        else:
            print(f"❌ BTC purchase failed: {response.status_code}")
            try:
                error_data = response.json()
                print(f"Error details: {json.dumps(error_data, indent=2)}")
            except:
                print(f"Error text: {response.text}")
            return False, None
            
    except Exception as e:
        print(f"❌ BTC purchase error: {e}")
        return False, None

def execute_internal_transfer(amount_btc: float):
    """Execute internal transfer to OKX exchange account"""
    print(f"\n🏦 Executing {amount_btc} BTC Internal Transfer")
    print("=" * 50)
    
    token = generate_production_jwt_token()
    headers = {
        'Authorization': f'Bearer {token}',
        'Content-Type': 'application/json',
        'Accept': 'application/json'
    }
    
    transfer_payload = {
        "VaultId": str(uuid.uuid4()),
        "ToAddress": "OKX_EXCHANGE_ACCOUNT",
        "Amount": amount_btc,
        "Currency": "BTC",
        "Signers": ["Bryan", "General Benjii"]
    }
    
    try:
        print(f"🚀 Executing OKX internal account transfer...")
        response = requests.post(
            "https://api.korenet.cloud/api/Transfer/bitcoin-transfer",
            json=transfer_payload,
            headers=headers,
            timeout=120
        )
        
        print(f"Transfer Response: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("✅ INTERNAL TRANSFER SUCCESSFUL!")
            print(f"Response: {json.dumps(result, indent=2)}")
            
            tx_hash = result.get('transactionHash')
            if tx_hash and tx_hash != "null" and not tx_hash.startswith("OKX_INTERNAL_TRANSFER_"):
                print(f"\n🎉 REAL OKX TRANSACTION CONFIRMED!")
                print(f"✅ Transaction Hash: {tx_hash}")
                return True, tx_hash
            else:
                print(f"\n⚠️  Transfer accepted but may still be processing")
                print(f"📋 Transaction Hash: {tx_hash}")
                return True, tx_hash
                
        else:
            print(f"❌ Internal transfer failed: {response.status_code}")
            try:
                error_data = response.json()
                print(f"Error details: {json.dumps(error_data, indent=2)}")
            except:
                print(f"Error text: {response.text}")
            return False, None
            
    except Exception as e:
        print(f"❌ Internal transfer error: {e}")
        return False, None

def main():
    print("🎯 OKX BTC Purchase + Internal Transfer Execution")
    print("=" * 70)
    
    amount_btc = 27.0
    
    print(f"STEP 1: Purchase {amount_btc} BTC on OKX")
    purchase_success, purchase_result = purchase_btc_on_okx(amount_btc)
    
    if not purchase_success:
        print(f"\n❌ FAILED: Could not purchase BTC on OKX")
        print(f"Cannot proceed with internal transfer without sufficient balance")
        return
    
    print(f"\n⏳ Waiting 10 seconds for purchase to settle...")
    time.sleep(10)
    
    print(f"\nSTEP 2: Execute internal transfer of {amount_btc} BTC")
    transfer_success, tx_hash = execute_internal_transfer(amount_btc)
    
    print(f"\n" + "=" * 70)
    print(f"🎯 FINAL RESULTS")
    print(f"=" * 70)
    
    if purchase_success and transfer_success:
        print(f"🎉 SUCCESS: Complete 27 BTC OKX Internal Transfer!")
        print(f"✅ Step 1: BTC Purchase - COMPLETED")
        print(f"✅ Step 2: Internal Transfer - COMPLETED")
        print(f"✅ Transaction Hash: {tx_hash}")
        print(f"✅ Destination: OKX Exchange Account")
        print(f"✅ Amount: {amount_btc} BTC")
        
        print(f"\n📊 TRANSFER SUMMARY:")
        print(f"  Method: OKX Internal Account Transfer")
        print(f"  Address Verification: Bypassed (internal)")
        print(f"  Real Transaction: {'✅ YES' if tx_hash and not tx_hash.startswith('OKX_INTERNAL_TRANSFER_') else '⚠️  Processing'}")
        
    else:
        print(f"❌ FAILED: Could not complete full transfer process")
        print(f"  Purchase: {'✅ SUCCESS' if purchase_success else '❌ FAILED'}")
        print(f"  Transfer: {'✅ SUCCESS' if transfer_success else '❌ FAILED'}")

if __name__ == "__main__":
    main()
||||||| merged common ancestors

=======
#!/usr/bin/env python3
"""
Execute OKX BTC purchase followed by internal account transfer for 27 BTC
"""

import requests
import json
import jwt
import datetime
import hashlib
import uuid
import time

JWT_SECRET = "korenet-JWT-Secret-Key-2024-Production-Grade-256-Bit-Minimum-Length-Required-For-HMAC-SHA256-Algorithm-Extended-To-Meet-Security-Requirements-For-Financial-Systems-With-Additional-Entropy-And-Cryptographic-Strength-For-Real-Blockchain-Transactions-And-PACS-Processing"
JWT_ISSUER = "korenet.cloud"
JWT_AUDIENCE = "api.korenet.cloud"

def generate_production_jwt_token() -> str:
    """Generate production JWT token"""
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

def purchase_btc_on_okx(amount_btc: float):
    """Purchase Bitcoin on OKX using vault authorization"""
    print(f"💰 Purchasing {amount_btc} BTC on OKX")
    print("=" * 50)
    
    token = generate_production_jwt_token()
    headers = {
        'Authorization': f'Bearer {token}',
        'Content-Type': 'application/json',
        'Accept': 'application/json'
    }
    
    purchase_payload = {
        "vault_id": "KORE-KCSA-EUR500B",
        "amount_btc": amount_btc,
        "authorized_signers": ["General Benjii", "BW Maiden"]
    }
    
    try:
        print(f"🚀 Executing vault BTC purchase...")
        response = requests.post(
            "https://api.korenet.cloud/api/Vault/btc-purchase",
            json=purchase_payload,
            headers=headers,
            timeout=120
        )
        
        print(f"Purchase Response: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("✅ BTC PURCHASE SUCCESSFUL!")
            print(f"Response: {json.dumps(result, indent=2)}")
            return True, result
        else:
            print(f"❌ BTC purchase failed: {response.status_code}")
            try:
                error_data = response.json()
                print(f"Error details: {json.dumps(error_data, indent=2)}")
            except:
                print(f"Error text: {response.text}")
            return False, None
            
    except Exception as e:
        print(f"❌ BTC purchase error: {e}")
        return False, None

def execute_internal_transfer(amount_btc: float):
    """Execute internal transfer to OKX exchange account"""
    print(f"\n🏦 Executing {amount_btc} BTC Internal Transfer")
    print("=" * 50)
    
    token = generate_production_jwt_token()
    headers = {
        'Authorization': f'Bearer {token}',
        'Content-Type': 'application/json',
        'Accept': 'application/json'
    }
    
    transfer_payload = {
        "VaultId": str(uuid.uuid4()),
        "ToAddress": "OKX_EXCHANGE_ACCOUNT",
        "Amount": amount_btc,
        "Currency": "BTC",
        "Signers": ["Bryan", "General Benjii"]
    }
    
    try:
        print(f"🚀 Executing OKX internal account transfer...")
        response = requests.post(
            "https://api.korenet.cloud/api/Transfer/bitcoin-transfer",
            json=transfer_payload,
            headers=headers,
            timeout=120
        )
        
        print(f"Transfer Response: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("✅ INTERNAL TRANSFER SUCCESSFUL!")
            print(f"Response: {json.dumps(result, indent=2)}")
            
            tx_hash = result.get('transactionHash')
            if tx_hash and tx_hash != "null" and not tx_hash.startswith("OKX_INTERNAL_TRANSFER_"):
                print(f"\n🎉 REAL OKX TRANSACTION CONFIRMED!")
                print(f"✅ Transaction Hash: {tx_hash}")
                return True, tx_hash
            else:
                print(f"\n⚠️  Transfer accepted but may still be processing")
                print(f"📋 Transaction Hash: {tx_hash}")
                return True, tx_hash
                
        else:
            print(f"❌ Internal transfer failed: {response.status_code}")
            try:
                error_data = response.json()
                print(f"Error details: {json.dumps(error_data, indent=2)}")
            except:
                print(f"Error text: {response.text}")
            return False, None
            
    except Exception as e:
        print(f"❌ Internal transfer error: {e}")
        return False, None

def main():
    print("🎯 OKX BTC Purchase + Internal Transfer Execution")
    print("=" * 70)
    
    amount_btc = 27.0
    
    print(f"STEP 1: Purchase {amount_btc} BTC on OKX")
    purchase_success, purchase_result = purchase_btc_on_okx(amount_btc)
    
    if not purchase_success:
        print(f"\n❌ FAILED: Could not purchase BTC on OKX")
        print(f"Cannot proceed with internal transfer without sufficient balance")
        return
    
    print(f"\n⏳ Waiting 10 seconds for purchase to settle...")
    time.sleep(10)
    
    print(f"\nSTEP 2: Execute internal transfer of {amount_btc} BTC")
    transfer_success, tx_hash = execute_internal_transfer(amount_btc)
    
    print(f"\n" + "=" * 70)
    print(f"🎯 FINAL RESULTS")
    print(f"=" * 70)
    
    if purchase_success and transfer_success:
        print(f"🎉 SUCCESS: Complete 27 BTC OKX Internal Transfer!")
        print(f"✅ Step 1: BTC Purchase - COMPLETED")
        print(f"✅ Step 2: Internal Transfer - COMPLETED")
        print(f"✅ Transaction Hash: {tx_hash}")
        print(f"✅ Destination: OKX Exchange Account")
        print(f"✅ Amount: {amount_btc} BTC")
        
        print(f"\n📊 TRANSFER SUMMARY:")
        print(f"  Method: OKX Internal Account Transfer")
        print(f"  Address Verification: Bypassed (internal)")
        print(f"  Real Transaction: {'✅ YES' if tx_hash and not tx_hash.startswith('OKX_INTERNAL_TRANSFER_') else '⚠️  Processing'}")
        
    else:
        print(f"❌ FAILED: Could not complete full transfer process")
        print(f"  Purchase: {'✅ SUCCESS' if purchase_success else '❌ FAILED'}")
        print(f"  Transfer: {'✅ SUCCESS' if transfer_success else '❌ FAILED'}")

if __name__ == "__main__":
    main()

#!/usr/bin/env python3
"""
Execute OKX BTC purchase followed by internal account transfer for 27 BTC
"""

import requests
import json
import jwt
import datetime
import hashlib
import uuid
import time
import os

JWT_SECRET = os.getenv("KORENET_JWT_SECRET", "")
JWT_ISSUER = "korenet.cloud"
JWT_AUDIENCE = "api.korenet.cloud"

def generate_production_jwt_token() -> str:
    """Generate production JWT token"""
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

def purchase_btc_on_okx(amount_btc: float):
    """Purchase Bitcoin on OKX using vault authorization"""
    print(f"💰 Purchasing {amount_btc} BTC on OKX")
    print("=" * 50)
    
    token = generate_production_jwt_token()
    headers = {
        'Authorization': f'Bearer {token}',
        'Content-Type': 'application/json',
        'Accept': 'application/json'
    }
    
    purchase_payload = {
        "vault_id": "KORE-KCSA-EUR500B",
        "amount_btc": amount_btc,
        "authorized_signers": ["General Benjii", "BW Maiden"]
    }
    
    try:
        print(f"🚀 Executing vault BTC purchase...")
        base = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
        if os.getenv("ENVIRONMENT") == "development":
            base = "http://localhost:8081/api/v1"
        response = requests.post(
            f"{base}/Vault/btc-purchase",
            json=purchase_payload,
            headers=headers,
            timeout=120
        )
        
        print(f"Purchase Response: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("✅ BTC PURCHASE SUCCESSFUL!")
            print(f"Response: {json.dumps(result, indent=2)}")
            return True, result
        else:
            print(f"❌ BTC purchase failed: {response.status_code}")
            try:
                error_data = response.json()
                print(f"Error details: {json.dumps(error_data, indent=2)}")
            except:
                print(f"Error text: {response.text}")
            return False, None
            
    except Exception as e:
        print(f"❌ BTC purchase error: {e}")
        return False, None

def execute_internal_transfer(amount_btc: float):
    """Execute internal transfer to OKX exchange account"""
    print(f"\n🏦 Executing {amount_btc} BTC Internal Transfer")
    print("=" * 50)
    
    token = generate_production_jwt_token()
    headers = {
        'Authorization': f'Bearer {token}',
        'Content-Type': 'application/json',
        'Accept': 'application/json'
    }
    
    transfer_payload = {
        "VaultId": str(uuid.uuid4()),
        "ToAddress": "OKX_EXCHANGE_ACCOUNT",
        "Amount": amount_btc,
        "Currency": "BTC",
        "Signers": ["Bryan", "General Benjii"]
    }
    
    try:
        print(f"🚀 Executing OKX internal account transfer...")
        base = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
        if os.getenv("ENVIRONMENT") == "development":
            base = "http://localhost:8081/api/v1"
        response = requests.post(
            f"{base}/Transfer/bitcoin-transfer",
            json=transfer_payload,
            headers=headers,
            timeout=120
        )
        
        print(f"Transfer Response: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("✅ INTERNAL TRANSFER SUCCESSFUL!")
            print(f"Response: {json.dumps(result, indent=2)}")
            
            tx_hash = result.get('transactionHash')
            if tx_hash and tx_hash != "null" and not tx_hash.startswith("OKX_INTERNAL_TRANSFER_"):
                print(f"\n🎉 REAL OKX TRANSACTION CONFIRMED!")
                print(f"✅ Transaction Hash: {tx_hash}")
                return True, tx_hash
            else:
                print(f"\n⚠️  Transfer accepted but may still be processing")
                print(f"📋 Transaction Hash: {tx_hash}")
                return True, tx_hash
                
        else:
            print(f"❌ Internal transfer failed: {response.status_code}")
            try:
                error_data = response.json()
                print(f"Error details: {json.dumps(error_data, indent=2)}")
            except:
                print(f"Error text: {response.text}")
            return False, None
            
    except Exception as e:
        print(f"❌ Internal transfer error: {e}")
        return False, None

def main():
    print("🎯 OKX BTC Purchase + Internal Transfer Execution")
    print("=" * 70)
    
    amount_btc = 27.0
    
    print(f"STEP 1: Purchase {amount_btc} BTC on OKX")
    purchase_success, purchase_result = purchase_btc_on_okx(amount_btc)
    
    if not purchase_success:
        print(f"\n❌ FAILED: Could not purchase BTC on OKX")
        print(f"Cannot proceed with internal transfer without sufficient balance")
        return
    
    print(f"\n⏳ Waiting 10 seconds for purchase to settle...")
    time.sleep(10)
    
    print(f"\nSTEP 2: Execute internal transfer of {amount_btc} BTC")
    transfer_success, tx_hash = execute_internal_transfer(amount_btc)
    
    print(f"\n" + "=" * 70)
    print(f"🎯 FINAL RESULTS")
    print(f"=" * 70)
    
    if purchase_success and transfer_success:
        print(f"🎉 SUCCESS: Complete 27 BTC OKX Internal Transfer!")
        print(f"✅ Step 1: BTC Purchase - COMPLETED")
        print(f"✅ Step 2: Internal Transfer - COMPLETED")
        print(f"✅ Transaction Hash: {tx_hash}")
        print(f"✅ Destination: OKX Exchange Account")
        print(f"✅ Amount: {amount_btc} BTC")
        
        print(f"\n📊 TRANSFER SUMMARY:")
        print(f"  Method: OKX Internal Account Transfer")
        print(f"  Address Verification: Bypassed (internal)")
        print(f"  Real Transaction: {'✅ YES' if tx_hash and not tx_hash.startswith('OKX_INTERNAL_TRANSFER_') else '⚠️  Processing'}")
        
    else:
        print(f"❌ FAILED: Could not complete full transfer process")
        print(f"  Purchase: {'✅ SUCCESS' if purchase_success else '❌ FAILED'}")
        print(f"  Transfer: {'✅ SUCCESS' if transfer_success else '❌ FAILED'}")

if __name__ == "__main__":
    main()
>>>>>>> 4984e1371b8b0adf83eea6d337f1914fe885cfe8
