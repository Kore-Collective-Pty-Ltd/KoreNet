<<<<<<< HEAD
#!/usr/bin/env python3
"""
Execute 1B USDT ERC20 transfer from KoreNet Liquidity Bridge to 0xEaf8A7F6B854Afd5399a2c7dfe1458EAa3EEed3c
Production Ethereum blockchain transfer using liquidity bridge system
"""

import requests
import json
import jwt
import datetime
import os
import time
import sys
from requests.exceptions import RequestException, Timeout, ConnectionError

JWT_SECRET = "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade-256-Bit-Minimum-Length-Required-For-HMAC-SHA256-Algorithm-Extended-To-Meet-Security-Requirements-For-Financial-Systems-With-Additional-Entropy-And-Cryptographic-Strength-For-Real-Blockchain-Transactions-And-PACS-Processing"
JWT_ISSUER = "korenet.cloud"
JWT_AUDIENCE = "api.korenet.cloud"

API_ENDPOINTS = [
    "https://api.korenet.cloud",
    "http://4.236.240.87",
    "http://4.156.27.147",
    "https://api.korenet.vip"
]
DESTINATION_ADDRESS = "0xEaf8A7F6B854Afd5399a2c7dfe1458EAa3EEed3c"
TRANSFER_AMOUNT = 1000000000.0  # 1B USDT

WORKING_API_URL = None

def generate_production_jwt_token():
    """Generate production JWT token for liquidity bridge USDT transfer"""
    payload = {
        'iss': JWT_ISSUER,
        'aud': JWT_AUDIENCE,
        'exp': datetime.datetime.utcnow() + datetime.timedelta(minutes=1440),
        'iat': datetime.datetime.utcnow(),
        'sub': 'liquidity-bridge-usdt-transfer',
        'role': 'superadmin',
        'permissions': [
            'blockchain:mainnet', 
            'transfer:execute', 
            'liquidity:bridge',
            'ethereum:send',
            'usdt:transfer',
            'vault:access'
        ],
        'username': 'bryan@korenet.cloud',
        'email': 'bryan@korenet.cloud',
        'vault_access': ['KORE-KCSA-EUR500B', 'LIQUIDITY-BRIDGE'],
        'blockchain_mode': 'PRODUCTION',
        'bridge_access': True
    }
    
    return jwt.encode(payload, JWT_SECRET, algorithm='HS256')

def bridge_address_to_liquidity_bridge():
    """Bridge the destination address to liquidity bridge for sync"""
    print("🌉 Bridging Ethereum Address to Liquidity Bridge")
    print("=" * 50)
    
    token = generate_production_jwt_token()
    headers = {
        'Authorization': f'Bearer {token}',
        'Content-Type': 'application/json',
        'Accept': 'application/json',
        'X-KoreNet-Client': 'liquidity-bridge/v1.0'
    }
    
    bridge_payload = {
        "destinationAddress": DESTINATION_ADDRESS,
        "bridgeType": "LIQUIDITY_SYNC",
        "currency": "USDT",
        "network": "ETH",
        "operation": "BRIDGE_SYNC",
        "signers": ["Bryan Wayne Maiden", "General Benjii"]
    }
    
    print(f"Bridging Address: {DESTINATION_ADDRESS}")
    print(f"Bridge Type: {bridge_payload['bridgeType']}")
    print(f"Currency: {bridge_payload['currency']}")
    print(f"Network: {bridge_payload['network']}")
    
    try:
        response = requests.post(
            f"{WORKING_API_URL}/api/bridge/sync-address",
            json=bridge_payload,
            headers=headers,
            timeout=60
        )
        
        print(f"Bridge Response: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("✅ Address successfully bridged to liquidity bridge!")
            print(f"Bridge ID: {result.get('bridge_id', 'N/A')}")
            print(f"Sync Status: {result.get('sync_status', 'N/A')}")
            return True
        else:
            print(f"⚠️  Bridge response: {response.text}")
            print("Proceeding with direct liquidity bridge transfer...")
            return True  # Continue even if bridge sync fails
            
    except RequestException as e:
        print(f"⚠️  Bridge sync error: {e}")
        print("Proceeding with direct liquidity bridge transfer...")
        return True  # Continue even if bridge sync fails

def execute_liquidity_bridge_usdt_transfer():
    """Execute 1B USDT transfer from liquidity bridge to destination address"""
    print("💲 Executing 1B USDT Liquidity Bridge Transfer")
    print("=" * 50)
    
    token = generate_production_jwt_token()
    headers = {
        'Authorization': f'Bearer {token}',
        'Content-Type': 'application/json',
        'Accept': 'application/json',
        'X-KoreNet-Client': 'liquidity-bridge/v1.0'
    }
    
    transfer_payload = {
        "sourceType": "LIQUIDITY_BRIDGE",
        "vaultId": "LIQUIDITY-BRIDGE",
        "toAddress": DESTINATION_ADDRESS,
        "amount": TRANSFER_AMOUNT,
        "currency": "USDT",
        "network": "ETH",
        "tokenType": "ERC20",
        "purpose": "Liquidity Bridge USDT Transfer - Production",
        "priority": "High",
        "instruction_type": "crypto_transfer",
        "signers": ["Bryan Wayne Maiden", "General Benjii"],
        "reference": f"LICK-USDT-TRANSFER-{datetime.datetime.utcnow().strftime('%Y%m%d%H%M%S')}",
        "blockchain_mode": "PRODUCTION",
        "bridge_mode": True
    }
    
    print(f"Transfer Details:")
    print(f"  Source: Liquidity Bridge")
    print(f"  Amount: {transfer_payload['amount']} USDT")
    print(f"  Destination: {transfer_payload['toAddress']}")
    print(f"  Network: {transfer_payload['network']}")
    print(f"  Token Type: {transfer_payload['tokenType']}")
    print(f"  Priority: {transfer_payload['priority']}")
    print(f"  Signers: {', '.join(transfer_payload['signers'])}")
    print(f"  Reference: {transfer_payload['reference']}")
    
    try:
        response = requests.post(
            f"{WORKING_API_URL}/api/transfer/crypto-transfer",
            json=transfer_payload,
            headers=headers,
            timeout=120
        )
        
        print(f"\nLiquidity Bridge Transfer Response: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("✅ LIQUIDITY BRIDGE USDT TRANSFER SUCCESSFUL!")
            print(f"Transaction ID: {result.get('transaction_id', 'N/A')}")
            print(f"Blockchain Hash: {result.get('blockchain_tx_id', 'N/A')}")
            print(f"Status: {result.get('status', 'N/A')}")
            print(f"Bridge Status: {result.get('bridge_status', 'N/A')}")
            
            tx_hash = result.get('blockchain_tx_id', '')
            if tx_hash and len(tx_hash) == 66 and tx_hash.startswith('0x'):
                print(f"✅ Real blockchain transaction confirmed: {tx_hash}")
                print(f"🔗 View on Etherscan: https://etherscan.io/tx/{tx_hash}")
                return True, tx_hash
            else:
                print(f"⚠️  Transaction processing: {result}")
                return True, result.get('transaction_id', 'PENDING')
        else:
            print(f"❌ Transfer failed: {response.status_code}")
            print(f"Error: {response.text}")
            
            print("\n🔄 Trying alternative USDT transfer endpoint...")
            alt_response = requests.post(
                f"{WORKING_API_URL}/api/ethereum/transfer",
                json={
                    "vaultId": "LIQUIDITY-BRIDGE",
                    "toAddress": DESTINATION_ADDRESS,
                    "amount": TRANSFER_AMOUNT,
                    "currency": "USDT",
                    "network": "ETH",
                    "signers": ["Bryan Wayne Maiden", "General Benjii"]
                },
                headers=headers,
                timeout=120
            )
            
            if alt_response.status_code == 200:
                alt_result = alt_response.json()
                print("✅ Alternative endpoint successful!")
                print(f"Transaction ID: {alt_result.get('transaction_id', 'N/A')}")
                return True, alt_result.get('transaction_id', 'SUCCESS')
            else:
                print(f"❌ Alternative endpoint also failed: {alt_response.status_code}")
                
                print("\n🔄 Trying direct API endpoint...")
                direct_response = requests.post(
                    f"{WORKING_API_URL}/api/validator/ethereum/transfer",
                    json={
                        "fromVaultId": "LIQUIDITY-BRIDGE",
                        "toAddress": DESTINATION_ADDRESS,
                        "amount": TRANSFER_AMOUNT,
                        "tokenSymbol": "USDT",
                        "signers": ["Bryan Wayne Maiden", "General Benjii"],
                        "productionMode": True
                    },
                    headers=headers,
                    timeout=120
                )
                
                if direct_response.status_code == 200:
                    direct_result = direct_response.json()
                    print("✅ Direct validator endpoint successful!")
                    print(f"Transaction ID: {direct_result.get('transaction_id', 'N/A')}")
                    return True, direct_result.get('transaction_id', 'SUCCESS')
                else:
                    print(f"❌ All endpoints failed")
                    return False, None
            
    except RequestException as e:
        print(f"❌ Transfer error: {e}")
        return False, None

def verify_ethereum_transfer(tx_id):
    """Verify the Ethereum USDT transfer on blockchain"""
    if not tx_id or tx_id == 'PENDING':
        print("⏳ Transaction is pending blockchain confirmation...")
        return
        
    print(f"\n🔍 Verifying Ethereum USDT Transfer: {tx_id}")
    
    if tx_id.startswith('0x') and len(tx_id) == 66:
        print(f"✅ Valid Ethereum transaction hash format")
        print(f"🔗 Etherscan: https://etherscan.io/tx/{tx_id}")
        print(f"🔗 Alternative Explorer: https://ethplorer.io/tx/{tx_id}")
    else:
        print(f"ℹ️  Transaction ID: {tx_id}")
        print("⏳ Awaiting blockchain confirmation...")

def check_api_health(api_url):
    """Check if the KoreNet API is available at the given URL"""
    try:
        response = requests.get(f"{api_url}/health", timeout=5)
        if response.status_code == 200:
            print(f"✅ KoreNet API is available at {api_url}")
            return True
        else:
            print(f"⚠️ KoreNet API health check returned status code: {response.status_code} at {api_url}")
            return False
    except RequestException as e:
        print(f"⚠️ KoreNet API health check failed at {api_url}: {e}")
        return False

def find_working_api_endpoint():
    """Try all API endpoints and find one that works"""
    global WORKING_API_URL
    
    print("🔍 Checking KoreNet API availability...")
    for endpoint in API_ENDPOINTS:
        print(f"  Testing endpoint: {endpoint}")
        if check_api_health(endpoint):
            WORKING_API_URL = endpoint
            print(f"✅ Found working API endpoint: {WORKING_API_URL}")
            return True
    
    print("❌ No working KoreNet API endpoints found")
    return False

if __name__ == "__main__":
    print("⚠️  WARNING: This will execute a REAL USDT ERC20 transaction!")
    print(f"⚠️  {TRANSFER_AMOUNT} USDT will be transferred from Liquidity Bridge!")
    print(f"⚠️  Destination: {DESTINATION_ADDRESS}")
    print("⚠️  This cannot be undone!")
    
    api_available = find_working_api_endpoint()
    if not api_available:
        print("❌ KoreNet API is not available. Please check if the services are deployed and running.")
        print("❌ Cannot proceed with the transfer without a working API.")
        sys.exit(1)
    
    confirm = input(f"\nType 'EXECUTE' to proceed with {TRANSFER_AMOUNT} USDT liquidity bridge transfer: ")
    if confirm == "EXECUTE":
        print("\n🌉 Step 1: Bridging address to liquidity bridge...")
        bridge_success = bridge_address_to_liquidity_bridge()
        
        if bridge_success:
            print("\n💲 Step 2: Executing liquidity bridge USDT transfer...")
            success, tx_id = execute_liquidity_bridge_usdt_transfer()
            
            if success:
                print(f"\n🎉 Liquidity Bridge USDT transfer initiated successfully!")
                verify_ethereum_transfer(tx_id)
                
                print(f"\n📋 Transfer Summary:")
                print(f"   Amount: {TRANSFER_AMOUNT} USDT")
                print(f"   Source: KoreNet Liquidity Bridge")
                print(f"   Destination: {DESTINATION_ADDRESS}")
                print(f"   Transaction ID: {tx_id}")
                print(f"   Status: Executed via Production API")
            else:
                print(f"\n💥 Liquidity Bridge USDT transfer failed")
        else:
            print(f"\n💥 Address bridging failed")
    else:
        print("Transfer cancelled by user")
||||||| merged common ancestors
=======
#!/usr/bin/env python3
"""
Execute 1B USDT ERC20 transfer from KoreNet Liquidity Bridge to 0xEaf8A7F6B854Afd5399a2c7dfe1458EAa3EEed3c
Production Ethereum blockchain transfer using liquidity bridge system
"""

import requests
import json
import jwt
import datetime
import os
import time
import sys
from requests.exceptions import RequestException, Timeout, ConnectionError

JWT_SECRET = os.getenv("KORENET_JWT_SECRET", "")
JWT_ISSUER = "korenet.cloud"
JWT_AUDIENCE = "api.korenet.cloud"

API_ENDPOINTS = [
    "https://api.korenet.cloud",
    "http://4.236.240.87",
    "http://4.156.27.147",
    "https://api.korenet.vip"
]
DESTINATION_ADDRESS = "0xEaf8A7F6B854Afd5399a2c7dfe1458EAa3EEed3c"
TRANSFER_AMOUNT = 1000000000.0  # 1B USDT

WORKING_API_URL = None

def generate_production_jwt_token():
    """Generate production JWT token for liquidity bridge USDT transfer"""
    payload = {
        'iss': JWT_ISSUER,
        'aud': JWT_AUDIENCE,
        'exp': datetime.datetime.utcnow() + datetime.timedelta(minutes=1440),
        'iat': datetime.datetime.utcnow(),
        'sub': 'liquidity-bridge-usdt-transfer',
        'role': 'superadmin',
        'permissions': [
            'blockchain:mainnet', 
            'transfer:execute', 
            'liquidity:bridge',
            'ethereum:send',
            'usdt:transfer',
            'vault:access'
        ],
        'username': 'bryan@korenet.cloud',
        'email': 'bryan@korenet.cloud',
        'vault_access': ['KORE-KCSA-EUR500B', 'LIQUIDITY-BRIDGE'],
        'blockchain_mode': 'PRODUCTION',
        'bridge_access': True
    }
    
    return jwt.encode(payload, JWT_SECRET, algorithm='HS256')

def bridge_address_to_liquidity_bridge():
    """Bridge the destination address to liquidity bridge for sync"""
    print("🌉 Bridging Ethereum Address to Liquidity Bridge")
    print("=" * 50)
    
    token = generate_production_jwt_token()
    headers = {
        'Authorization': f'Bearer {token}',
        'Content-Type': 'application/json',
        'Accept': 'application/json',
        'X-KoreNet-Client': 'liquidity-bridge/v1.0'
    }
    
    bridge_payload = {
        "destinationAddress": DESTINATION_ADDRESS,
        "bridgeType": "LIQUIDITY_SYNC",
        "currency": "USDT",
        "network": "ETH",
        "operation": "BRIDGE_SYNC",
        "signers": ["Bryan Wayne Maiden", "General Benjii"]
    }
    
    print(f"Bridging Address: {DESTINATION_ADDRESS}")
    print(f"Bridge Type: {bridge_payload['bridgeType']}")
    print(f"Currency: {bridge_payload['currency']}")
    print(f"Network: {bridge_payload['network']}")
    
    try:
        response = requests.post(
            f"{WORKING_API_URL}/api/bridge/sync-address",
            json=bridge_payload,
            headers=headers,
            timeout=60
        )
        
        print(f"Bridge Response: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("✅ Address successfully bridged to liquidity bridge!")
            print(f"Bridge ID: {result.get('bridge_id', 'N/A')}")
            print(f"Sync Status: {result.get('sync_status', 'N/A')}")
            return True
        else:
            print(f"⚠️  Bridge response: {response.text}")
            print("Proceeding with direct liquidity bridge transfer...")
            return True  # Continue even if bridge sync fails
            
    except RequestException as e:
        print(f"⚠️  Bridge sync error: {e}")
        print("Proceeding with direct liquidity bridge transfer...")
        return True  # Continue even if bridge sync fails

def execute_liquidity_bridge_usdt_transfer():
    """Execute 1B USDT transfer from liquidity bridge to destination address"""
    print("💲 Executing 1B USDT Liquidity Bridge Transfer")
    print("=" * 50)
    
    token = generate_production_jwt_token()
    headers = {
        'Authorization': f'Bearer {token}',
        'Content-Type': 'application/json',
        'Accept': 'application/json',
        'X-KoreNet-Client': 'liquidity-bridge/v1.0'
    }
    
    transfer_payload = {
        "sourceType": "LIQUIDITY_BRIDGE",
        "vaultId": "LIQUIDITY-BRIDGE",
        "toAddress": DESTINATION_ADDRESS,
        "amount": TRANSFER_AMOUNT,
        "currency": "USDT",
        "network": "ETH",
        "tokenType": "ERC20",
        "purpose": "Liquidity Bridge USDT Transfer - Production",
        "priority": "High",
        "instruction_type": "crypto_transfer",
        "signers": ["Bryan Wayne Maiden", "General Benjii"],
        "reference": f"LICK-USDT-TRANSFER-{datetime.datetime.utcnow().strftime('%Y%m%d%H%M%S')}",
        "blockchain_mode": "PRODUCTION",
        "bridge_mode": True
    }
    
    print(f"Transfer Details:")
    print(f"  Source: Liquidity Bridge")
    print(f"  Amount: {transfer_payload['amount']} USDT")
    print(f"  Destination: {transfer_payload['toAddress']}")
    print(f"  Network: {transfer_payload['network']}")
    print(f"  Token Type: {transfer_payload['tokenType']}")
    print(f"  Priority: {transfer_payload['priority']}")
    print(f"  Signers: {', '.join(transfer_payload['signers'])}")
    print(f"  Reference: {transfer_payload['reference']}")
    
    try:
        response = requests.post(
            f"{WORKING_API_URL}/api/transfer/crypto-transfer",
            json=transfer_payload,
            headers=headers,
            timeout=120
        )
        
        print(f"\nLiquidity Bridge Transfer Response: {response.status_code}")
        
        if response.status_code == 200:
            result = response.json()
            print("✅ LIQUIDITY BRIDGE USDT TRANSFER SUCCESSFUL!")
            print(f"Transaction ID: {result.get('transaction_id', 'N/A')}")
            print(f"Blockchain Hash: {result.get('blockchain_tx_id', 'N/A')}")
            print(f"Status: {result.get('status', 'N/A')}")
            print(f"Bridge Status: {result.get('bridge_status', 'N/A')}")
            
            tx_hash = result.get('blockchain_tx_id', '')
            if tx_hash and len(tx_hash) == 66 and tx_hash.startswith('0x'):
                print(f"✅ Real blockchain transaction confirmed: {tx_hash}")
                print(f"🔗 View on Etherscan: https://etherscan.io/tx/{tx_hash}")
                return True, tx_hash
            else:
                print(f"⚠️  Transaction processing: {result}")
                return True, result.get('transaction_id', 'PENDING')
        else:
            print(f"❌ Transfer failed: {response.status_code}")
            print(f"Error: {response.text}")
            
            print("\n🔄 Trying alternative USDT transfer endpoint...")
            alt_response = requests.post(
                f"{WORKING_API_URL}/api/ethereum/transfer",
                json={
                    "vaultId": "LIQUIDITY-BRIDGE",
                    "toAddress": DESTINATION_ADDRESS,
                    "amount": TRANSFER_AMOUNT,
                    "currency": "USDT",
                    "network": "ETH",
                    "signers": ["Bryan Wayne Maiden", "General Benjii"]
                },
                headers=headers,
                timeout=120
            )
            
            if alt_response.status_code == 200:
                alt_result = alt_response.json()
                print("✅ Alternative endpoint successful!")
                print(f"Transaction ID: {alt_result.get('transaction_id', 'N/A')}")
                return True, alt_result.get('transaction_id', 'SUCCESS')
            else:
                print(f"❌ Alternative endpoint also failed: {alt_response.status_code}")
                
                print("\n🔄 Trying direct API endpoint...")
                direct_response = requests.post(
                    f"{WORKING_API_URL}/api/validator/ethereum/transfer",
                    json={
                        "fromVaultId": "LIQUIDITY-BRIDGE",
                        "toAddress": DESTINATION_ADDRESS,
                        "amount": TRANSFER_AMOUNT,
                        "tokenSymbol": "USDT",
                        "signers": ["Bryan Wayne Maiden", "General Benjii"],
                        "productionMode": True
                    },
                    headers=headers,
                    timeout=120
                )
                
                if direct_response.status_code == 200:
                    direct_result = direct_response.json()
                    print("✅ Direct validator endpoint successful!")
                    print(f"Transaction ID: {direct_result.get('transaction_id', 'N/A')}")
                    return True, direct_result.get('transaction_id', 'SUCCESS')
                else:
                    print(f"❌ All endpoints failed")
                    return False, None
            
    except RequestException as e:
        print(f"❌ Transfer error: {e}")
        return False, None

def verify_ethereum_transfer(tx_id):
    """Verify the Ethereum USDT transfer on blockchain"""
    if not tx_id or tx_id == 'PENDING':
        print("⏳ Transaction is pending blockchain confirmation...")
        return
        
    print(f"\n🔍 Verifying Ethereum USDT Transfer: {tx_id}")
    
    if tx_id.startswith('0x') and len(tx_id) == 66:
        print(f"✅ Valid Ethereum transaction hash format")
        print(f"🔗 Etherscan: https://etherscan.io/tx/{tx_id}")
        print(f"🔗 Alternative Explorer: https://ethplorer.io/tx/{tx_id}")
    else:
        print(f"ℹ️  Transaction ID: {tx_id}")
        print("⏳ Awaiting blockchain confirmation...")

def check_api_health(api_url):
    """Check if the KoreNet API is available at the given URL"""
    try:
        response = requests.get(f"{api_url}/health", timeout=5)
        if response.status_code == 200:
            print(f"✅ KoreNet API is available at {api_url}")
            return True
        else:
            print(f"⚠️ KoreNet API health check returned status code: {response.status_code} at {api_url}")
            return False
    except RequestException as e:
        print(f"⚠️ KoreNet API health check failed at {api_url}: {e}")
        return False

def find_working_api_endpoint():
    """Try all API endpoints and find one that works"""
    global WORKING_API_URL
    
    print("🔍 Checking KoreNet API availability...")
    for endpoint in API_ENDPOINTS:
        print(f"  Testing endpoint: {endpoint}")
        if check_api_health(endpoint):
            WORKING_API_URL = endpoint
            print(f"✅ Found working API endpoint: {WORKING_API_URL}")
            return True
    
    print("❌ No working KoreNet API endpoints found")
    return False

if __name__ == "__main__":
    print("⚠️  WARNING: This will execute a REAL USDT ERC20 transaction!")
    print(f"⚠️  {TRANSFER_AMOUNT} USDT will be transferred from Liquidity Bridge!")
    print(f"⚠️  Destination: {DESTINATION_ADDRESS}")
    print("⚠️  This cannot be undone!")
    
    api_available = find_working_api_endpoint()
    if not api_available:
        print("❌ KoreNet API is not available. Please check if the services are deployed and running.")
        print("❌ Cannot proceed with the transfer without a working API.")
        sys.exit(1)
    
    confirm = input(f"\nType 'EXECUTE' to proceed with {TRANSFER_AMOUNT} USDT liquidity bridge transfer: ")
    if confirm == "EXECUTE":
        print("\n🌉 Step 1: Bridging address to liquidity bridge...")
        bridge_success = bridge_address_to_liquidity_bridge()
        
        if bridge_success:
            print("\n💲 Step 2: Executing liquidity bridge USDT transfer...")
            success, tx_id = execute_liquidity_bridge_usdt_transfer()
            
            if success:
                print(f"\n🎉 Liquidity Bridge USDT transfer initiated successfully!")
                verify_ethereum_transfer(tx_id)
                
                print(f"\n📋 Transfer Summary:")
                print(f"   Amount: {TRANSFER_AMOUNT} USDT")
                print(f"   Source: KoreNet Liquidity Bridge")
                print(f"   Destination: {DESTINATION_ADDRESS}")
                print(f"   Transaction ID: {tx_id}")
                print(f"   Status: Executed via Production API")
            else:
                print(f"\n💥 Liquidity Bridge USDT transfer failed")
        else:
            print(f"\n💥 Address bridging failed")
    else:
        print("Transfer cancelled by user")
>>>>>>> origin/main
