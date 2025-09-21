<<<<<<< HEAD
#!/usr/bin/env python3
"""
Test real Bitcoin blockchain transfer using production configuration
"""

import requests
import json
import jwt
import datetime

JWT_SECRET = "korenet-JWT-Secret-Key-2024-Production-Grade-256-Bit-Minimum-Length-Required-For-HMAC-SHA256-Algorithm-Extended-To-Meet-Security-Requirements-For-Financial-Systems-With-Additional-Entropy-And-Cryptographic-Strength-For-Real-Blockchain-Transactions-And-PACS-Processing"
JWT_ISSUER = "korenet.cloud"
JWT_AUDIENCE = "api.korenet.cloud"

def generate_jwt_token():
    """Generate JWT token for real Bitcoin transfer"""
    payload = {
        'iss': JWT_ISSUER,
        'aud': JWT_AUDIENCE,
        'exp': datetime.datetime.utcnow() + datetime.timedelta(minutes=1440),
        'iat': datetime.datetime.utcnow(),
        'sub': 'real-bitcoin-transfer',
        'role': 'superadmin',
        'permissions': ['blockchain:mainnet', 'transfer:execute'],
        'username': 'bryan@korenet.cloud',
        'email': 'bryan@korenet.cloud',
        'vault_access': ['KORE-KCSA-EUR500B'],
        'blockchain_mode': 'PRODUCTION'
    }
    
    return jwt.encode(payload, JWT_SECRET, algorithm='HS256')

def execute_real_bitcoin_transfer():
    """Execute real 27 BTC transfer to Exodus wallet"""
    print("₿ Executing Real 27 BTC Transfer")
    print("=" * 50)
    
    token = generate_jwt_token()
    headers = {
        'Authorization': f'Bearer {token}',
        'Content-Type': 'application/json',
        'Accept': 'application/json'
    }
    
    transfer_payload = {
        "vaultId": "KORE-KCSA-EUR500B",
        "amount": 27.0,
        "currency": "BTC",
        "target_account": "bc1qv0f939mswqf332gy565wqs3ftsahsghmw3knyd",
        "instruction_type": "transfer",
        "signers": ["General Benjii", "BW Maiden"],
        "reference": "Real Bitcoin Transfer - 27 BTC to Exodus Wallet"
    }
    
    print(f"Transfer Details:")
    print(f"  Amount: {transfer_payload['amount']} BTC")
    print(f"  Destination: {transfer_payload['target_account']}")
    print(f"  Vault: {transfer_payload['vaultId']}")
    print(f"  Signers: {', '.join(transfer_payload['signers'])}")
    
    try:
        response = requests.post(
            "https://api.korenet.cloud/api/vault/transfer-to-wallet",
            json=transfer_payload,
            headers=headers,
            timeout=60
        )
        
        print(f"\nTransfer Response: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("✅ REAL BITCOIN TRANSFER SUCCESSFUL!")
            print(f"Transaction ID: {result.get('transaction_id', 'N/A')}")
            print(f"Blockchain Hash: {result.get('blockchain_tx_id', 'N/A')}")
            print(f"Status: {result.get('status', 'N/A')}")
            
            tx_hash = result.get('blockchain_tx_id', '')
            if len(tx_hash) == 64 and tx_hash.isalnum():
                print(f"✅ Real blockchain transaction confirmed: {tx_hash}")
                print(f"🔗 View on blockchain: https://blockstream.info/tx/{tx_hash}")
                return True
            else:
                print(f"⚠️  Transaction hash format suggests mock transaction: {tx_hash}")
                return False
        else:
            print(f"❌ Transfer failed: {response.status_code}")
            print(f"Error: {response.text}")
            return False
            
    except Exception as e:
        print(f"❌ Transfer error: {e}")
        return False

if __name__ == "__main__":
    print("⚠️  WARNING: This will execute a REAL Bitcoin transaction!")
    print("⚠️  27 BTC will be transferred to the Exodus wallet!")
    print("⚠️  This cannot be undone!")
    
    confirm = input("\nType 'CONFIRM' to proceed with real Bitcoin transfer: ")
    if confirm == "CONFIRM":
        success = execute_real_bitcoin_transfer()
        if success:
            print("\n🎉 Real Bitcoin transfer completed successfully!")
        else:
            print("\n💥 Real Bitcoin transfer failed")
    else:
        print("Transfer cancelled by user")
||||||| merged common ancestors

=======
#!/usr/bin/env python3
"""
Test real Bitcoin blockchain transfer using production configuration
"""

import requests
import json
import jwt
import datetime

JWT_SECRET = "korenet-JWT-Secret-Key-2024-Production-Grade-256-Bit-Minimum-Length-Required-For-HMAC-SHA256-Algorithm-Extended-To-Meet-Security-Requirements-For-Financial-Systems-With-Additional-Entropy-And-Cryptographic-Strength-For-Real-Blockchain-Transactions-And-PACS-Processing"
JWT_ISSUER = "korenet.cloud"
JWT_AUDIENCE = "api.korenet.cloud"

def generate_jwt_token():
    """Generate JWT token for real Bitcoin transfer"""
    payload = {
        'iss': JWT_ISSUER,
        'aud': JWT_AUDIENCE,
        'exp': datetime.datetime.utcnow() + datetime.timedelta(minutes=1440),
        'iat': datetime.datetime.utcnow(),
        'sub': 'real-bitcoin-transfer',
        'role': 'superadmin',
        'permissions': ['blockchain:mainnet', 'transfer:execute'],
        'username': 'bryan@korenet.cloud',
        'email': 'bryan@korenet.cloud',
        'vault_access': ['KORE-KCSA-EUR500B'],
        'blockchain_mode': 'PRODUCTION'
    }
    
    return jwt.encode(payload, JWT_SECRET, algorithm='HS256')

def execute_real_bitcoin_transfer():
    """Execute real 27 BTC transfer to Exodus wallet"""
    print("₿ Executing Real 27 BTC Transfer")
    print("=" * 50)
    
    token = generate_jwt_token()
    headers = {
        'Authorization': f'Bearer {token}',
        'Content-Type': 'application/json',
        'Accept': 'application/json'
    }
    
    transfer_payload = {
        "vaultId": "KORE-KCSA-EUR500B",
        "amount": 27.0,
        "currency": "BTC",
        "target_account": "bc1qv0f939mswqf332gy565wqs3ftsahsghmw3knyd",
        "instruction_type": "transfer",
        "signers": ["General Benjii", "BW Maiden"],
        "reference": "Real Bitcoin Transfer - 27 BTC to Exodus Wallet"
    }
    
    print(f"Transfer Details:")
    print(f"  Amount: {transfer_payload['amount']} BTC")
    print(f"  Destination: {transfer_payload['target_account']}")
    print(f"  Vault: {transfer_payload['vaultId']}")
    print(f"  Signers: {', '.join(transfer_payload['signers'])}")
    
    try:
        response = requests.post(
            "https://api.korenet.cloud/api/vault/transfer-to-wallet",
            json=transfer_payload,
            headers=headers,
            timeout=60
        )
        
        print(f"\nTransfer Response: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("✅ REAL BITCOIN TRANSFER SUCCESSFUL!")
            print(f"Transaction ID: {result.get('transaction_id', 'N/A')}")
            print(f"Blockchain Hash: {result.get('blockchain_tx_id', 'N/A')}")
            print(f"Status: {result.get('status', 'N/A')}")
            
            tx_hash = result.get('blockchain_tx_id', '')
            if len(tx_hash) == 64 and tx_hash.isalnum():
                print(f"✅ Real blockchain transaction confirmed: {tx_hash}")
                print(f"🔗 View on blockchain: https://blockstream.info/tx/{tx_hash}")
                return True
            else:
                print(f"⚠️  Transaction hash format suggests mock transaction: {tx_hash}")
                return False
        else:
            print(f"❌ Transfer failed: {response.status_code}")
            print(f"Error: {response.text}")
            return False
            
    except Exception as e:
        print(f"❌ Transfer error: {e}")
        return False

if __name__ == "__main__":
    print("⚠️  WARNING: This will execute a REAL Bitcoin transaction!")
    print("⚠️  27 BTC will be transferred to the Exodus wallet!")
    print("⚠️  This cannot be undone!")
    
    confirm = input("\nType 'CONFIRM' to proceed with real Bitcoin transfer: ")
    if confirm == "CONFIRM":
        success = execute_real_bitcoin_transfer()
        if success:
            print("\n🎉 Real Bitcoin transfer completed successfully!")
        else:
            print("\n💥 Real Bitcoin transfer failed")
    else:
        print("Transfer cancelled by user")

#!/usr/bin/env python3
"""
Test real Bitcoin blockchain transfer using production configuration
"""

import requests
import json
import jwt
import datetime

import os
JWT_SECRET = os.getenv("KORENET_JWT_SECRET", "")
JWT_ISSUER = "korenet.cloud"
JWT_AUDIENCE = "api.korenet.cloud"

def generate_jwt_token():
    """Generate JWT token for real Bitcoin transfer"""
    payload = {
        'iss': JWT_ISSUER,
        'aud': JWT_AUDIENCE,
        'exp': datetime.datetime.utcnow() + datetime.timedelta(minutes=1440),
        'iat': datetime.datetime.utcnow(),
        'sub': 'real-bitcoin-transfer',
        'role': 'superadmin',
        'permissions': ['blockchain:mainnet', 'transfer:execute'],
        'username': 'bryan@korenet.cloud',
        'email': 'bryan@korenet.cloud',
        'vault_access': ['KORE-KCSA-EUR500B'],
        'blockchain_mode': 'PRODUCTION'
    }
    
    return jwt.encode(payload, JWT_SECRET, algorithm='HS256')

def execute_real_bitcoin_transfer():
    """Execute real 27 BTC transfer to Exodus wallet"""
    print("₿ Executing Real 27 BTC Transfer")
    print("=" * 50)
    
    token = generate_jwt_token()
    headers = {
        'Authorization': f'Bearer {token}',
        'Content-Type': 'application/json',
        'Accept': 'application/json'
    }
    
    transfer_payload = {
        "vaultId": "KORE-KCSA-EUR500B",
        "amount": 27.0,
        "currency": "BTC",
        "target_account": "bc1qv0f939mswqf332gy565wqs3ftsahsghmw3knyd",
        "instruction_type": "transfer",
        "signers": ["General Benjii", "BW Maiden"],
        "reference": "Real Bitcoin Transfer - 27 BTC to Exodus Wallet"
    }
    
    print(f"Transfer Details:")
    print(f"  Amount: {transfer_payload['amount']} BTC")
    print(f"  Destination: {transfer_payload['target_account']}")
    print(f"  Vault: {transfer_payload['vaultId']}")
    print(f"  Signers: {', '.join(transfer_payload['signers'])}")
    
    try:
        base = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
        if os.getenv("ENVIRONMENT") == "development":
            base = "http://localhost:8081/api/v1"
        response = requests.post(
            f"{base}/vault/transfer-to-wallet",
            json=transfer_payload,
            headers=headers,
            timeout=60
        )
        
        print(f"\nTransfer Response: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("✅ REAL BITCOIN TRANSFER SUCCESSFUL!")
            print(f"Transaction ID: {result.get('transaction_id', 'N/A')}")
            print(f"Blockchain Hash: {result.get('blockchain_tx_id', 'N/A')}")
            print(f"Status: {result.get('status', 'N/A')}")
            
            tx_hash = result.get('blockchain_tx_id', '')
            if len(tx_hash) == 64 and tx_hash.isalnum():
                print(f"✅ Real blockchain transaction confirmed: {tx_hash}")
                print(f"🔗 View on blockchain: https://blockstream.info/tx/{tx_hash}")
                return True
            else:
                print(f"⚠️  Transaction hash format suggests mock transaction: {tx_hash}")
                return False
        else:
            print(f"❌ Transfer failed: {response.status_code}")
            print(f"Error: {response.text}")
            return False
            
    except Exception as e:
        print(f"❌ Transfer error: {e}")
        return False

if __name__ == "__main__":
    print("⚠️  WARNING: This will execute a REAL Bitcoin transaction!")
    print("⚠️  27 BTC will be transferred to the Exodus wallet!")
    print("⚠️  This cannot be undone!")
    
    confirm = input("\nType 'CONFIRM' to proceed with real Bitcoin transfer: ")
    if confirm == "CONFIRM":
        success = execute_real_bitcoin_transfer()
        if success:
            print("\n🎉 Real Bitcoin transfer completed successfully!")
        else:
            print("\n💥 Real Bitcoin transfer failed")
    else:
        print("Transfer cancelled by user")
>>>>>>> 4984e1371b8b0adf83eea6d337f1914fe885cfe8
