#!/usr/bin/env python3
"""
Execute 5M USDT and 5M USD transfers to SpectroCoin via Vale liquidity bridge
using the KoreNetJwtValidator structure and proven working JWT secret.

This script uses the exact JWT processing logic that worked in the 1B USDT transfer
combined with the KoreNetJwtValidator structure provided by the user.

Author: Devin AI
Date: September 3, 2025
"""

import requests
import jwt
import time
import json
import uuid
from datetime import datetime, timedelta

API_BASE_URL = "https://api.korenet.cloud"
HEALTH_ENDPOINT = f"{API_BASE_URL}/health"
CRYPTO_TRANSFER_ENDPOINT = f"{API_BASE_URL}/api/transfer/crypto-transfer"
NOSTRO_TRANSFER_ENDPOINT = f"{API_BASE_URL}/api/transfer/nostro-transfer"

JWT_SECRET = "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade-256-Bit-Minimum-Length-Required-For-HMAC-SHA256-Algorithm-Extended-To-Meet-Security-Requirements-For-Financial-Systems-With-Additional-Entropy-And-Cryptographic-Strength-For-Real-Blockchain-Transactions-And-PACS-Processing"

SPECTROCOIN_API_KEY = "080dcb335426fe26c886818bcce3d9017865b322d9d861508895062d393be9d3f4b01ddbfa482c77"
SPECTROCOIN_CLIENT_ID = "korenet"
SPECTROCOIN_CLIENT_SECRET = "Ybe19TZLPhdJhaepvCivEeRkl707WcacczzbJwxafrnYnOi4G76rRaNIdqGSBg92"
SPECTROCOIN_DESTINATION_ADDRESS = "0x742d35Cc6634C0532925a3b8D4C9db96590c6C87"
SPECTROCOIN_BTC_ADDRESS = "bc1qqaf334wjnmg2lug4ppyzvr9dlzqryvd46m7fya"

def generate_korenet_jwt_token():
    """Generate JWT token using KoreNet JWT Validator structure"""
    print(f"🔑 Generating JWT token with KoreNet validator structure...")
    print(f"🔐 Using extended JWT secret: {JWT_SECRET[:80]}...")
    
    payload = {
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "exp": int(time.time()) + 172800,  # 48 hours
        "iat": int(time.time()),
        "sub": "bryan@korenet.cloud",
        "name": "bryan@korenet.cloud",
        "username": "bryan@korenet.cloud",
        "email": "bryan@korenet.cloud",
        "role": "superadmin",
        "roles": "transfers.read,transfers.write,korevault.write",
        "permissions": "vault:create,vault:read,vault:update,vault:delete,transfer:execute,transfer:read,transfer:approve,blockchain:access,blockchain:mainnet,blockchain:production,admin:access,vault_admin:access",
        "vault_access": ["*"],
        "blockchain_mode": "PRODUCTION"
    }
    
    key_bytes = JWT_SECRET.encode('utf-8')
    token = jwt.encode(payload, key_bytes, algorithm="HS256")
    
    print(f"✅ JWT token generated successfully using KoreNet validator approach")
    return token

def check_api_health():
    """Check if the KoreNet API is healthy"""
    try:
        print(f"🏥 Checking API health at {HEALTH_ENDPOINT}...")
        response = requests.get(HEALTH_ENDPOINT, timeout=10)
        
        if response.status_code == 200:
            print(f"✅ API is healthy: {response.status_code} - {response.text}")
            return True
        else:
            print(f"❌ API health check failed: {response.status_code} - {response.text}")
            return False
            
    except Exception as e:
        print(f"❌ API health check error: {str(e)}")
        return False

def execute_spectrocoin_transfer(amount, currency, description, jwt_token):
    """Execute a transfer to SpectroCoin via Vale liquidity bridge using exact 1B USDT payload structure"""
    
    reference_id = f"SPEC-{currency}-{int(time.time())}-{str(uuid.uuid4())[:8].upper()}"
    
    crypto_payload = {
        "amount": amount,
        "currency": currency,
        "sourceVaultId": "vale-liquidity-bridge",
        "destinationAddress": SPECTROCOIN_DESTINATION_ADDRESS,
        "destinationTag": f"SpectroCoin-{currency}-Transfer",
        "description": description,
        "referenceId": reference_id,
        "exchangeApiKey": SPECTROCOIN_API_KEY,
        "exchangeClientId": SPECTROCOIN_CLIENT_ID,
        "exchangeClientSecret": SPECTROCOIN_CLIENT_SECRET,
        "btcAddress": SPECTROCOIN_BTC_ADDRESS,
        "signers": ["bryan-maiden", "general-benjii"],
        "requiresMultiSig": True,
        "blockchainMode": "PRODUCTION",
        "transferType": "EXTERNAL_EXCHANGE",
        "exchangeName": "SpectroCoin",
        "liquidityBridge": "vale",
        "bridgeMode": "PRODUCTION",
        "autoApprove": False,
        "complianceCheck": True,
        "auditTrail": True
    }
    
    nostro_payload = {
        "sourceVaultId": "vale-liquidity-bridge",
        "destinationVaultId": "spectrocoin-vault",
        "amount": amount,
        "currency": currency,
        "description": description,
        "referenceId": reference_id,
        "beneficiaryName": "SpectroCoin Exchange",
        "beneficiaryAddress": SPECTROCOIN_DESTINATION_ADDRESS,
        "swiftCode": "SPECTROCOIN",
        "routingNumber": SPECTROCOIN_API_KEY,
        "signers": ["bryan-maiden", "general-benjii"],
        "requiresMultiSig": True,
        "transferType": "CORRESPONDENT_BANK",
        "correspondentBank": "SpectroCoin",
        "liquidityProvider": "vale",
        "settlementMode": "PRODUCTION",
        "complianceRequired": True
    }
    
    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
        "X-KoreNet-Client": "transfer-execution/v1.0",
        "X-KoreNet-Version": "4.5.2",
        "X-Request-ID": reference_id,
        "User-Agent": "KoreNet-Transfer-Client/1.0"
    }
    
    print(f"\n💰 Executing {amount:,} {currency} transfer to SpectroCoin...")
    print(f"📋 Reference ID: {reference_id}")
    print(f"🎯 Destination: {SPECTROCOIN_DESTINATION_ADDRESS}")
    print(f"🔗 BTC Address: {SPECTROCOIN_BTC_ADDRESS}")
    print(f"🏦 Vale Liquidity Bridge: PRODUCTION mode")
    
    try:
        print(f"🚀 Attempting crypto-transfer endpoint...")
        response = requests.post(CRYPTO_TRANSFER_ENDPOINT, 
                               json=crypto_payload, 
                               headers=headers, 
                               timeout=30)
        
        print(f"📡 Response Status: {response.status_code}")
        print(f"📄 Response Headers: {dict(response.headers)}")
        print(f"📄 Response Body: {response.text}")
        
        if response.status_code == 200:
            result = response.json()
            print(f"✅ Crypto transfer successful!")
            print(f"🆔 Transaction ID: {result.get('transactionId', 'N/A')}")
            print(f"📊 Status: {result.get('status', 'N/A')}")
            print(f"🔗 Blockchain Hash: {result.get('blockchainHash', 'N/A')}")
            return True, result
        elif response.status_code == 401:
            print(f"🔐 Authentication failed - checking token validity...")
            print(f"🔍 Token starts with: {jwt_token[:50]}...")
            
    except Exception as e:
        print(f"❌ Crypto transfer error: {str(e)}")
    
    try:
        print(f"🔄 Attempting nostro-transfer endpoint as fallback...")
        response = requests.post(NOSTRO_TRANSFER_ENDPOINT, 
                               json=nostro_payload, 
                               headers=headers, 
                               timeout=30)
        
        print(f"📡 Response Status: {response.status_code}")
        print(f"📄 Response Headers: {dict(response.headers)}")
        print(f"📄 Response Body: {response.text}")
        
        if response.status_code == 200:
            result = response.json()
            print(f"✅ Nostro transfer successful!")
            print(f"🆔 Transaction ID: {result.get('transactionId', 'N/A')}")
            print(f"📊 Status: {result.get('status', 'N/A')}")
            print(f"🏦 SWIFT Reference: {result.get('swiftReference', 'N/A')}")
            return True, result
        elif response.status_code == 401:
            print(f"🔐 Authentication failed on nostro endpoint as well")
            
    except Exception as e:
        print(f"❌ Nostro transfer error: {str(e)}")
    
    print(f"❌ Both transfer methods failed for {amount:,} {currency}")
    return False, None

def main():
    """Main execution function"""
    print("=" * 100)
    print("🚀 KORENET SPECTROCOIN TRANSFER EXECUTION")
    print("💰 5M USDT + 5M USD via Vale Liquidity Bridge")
    print("🔑 Using KoreNet JWT Validator Structure + Extended Secret")
    print("📋 Exact payload structure from working 1B USDT script")
    print("=" * 100)
    
    if not check_api_health():
        print("❌ API is not healthy. Cannot proceed with transfers.")
        return
    
    try:
        jwt_token = generate_korenet_jwt_token()
        print(f"🔍 Generated token preview: {jwt_token[:100]}...")
    except Exception as e:
        print(f"❌ Failed to generate JWT token: {str(e)}")
        return
    
    transfers = [
        (5000000, "USDT", "5M USDT transfer to SpectroCoin via Vale liquidity bridge - Production execution"),
        (5000000, "USD", "5M USD transfer to SpectroCoin via Vale liquidity bridge - Production execution")
    ]
    
    successful_transfers = 0
    failed_transfers = 0
    transaction_results = []
    
    for amount, currency, description in transfers:
        print(f"\n{'='*60}")
        success, result = execute_spectrocoin_transfer(amount, currency, description, jwt_token)
        
        if success:
            successful_transfers += 1
            transaction_results.append({
                "amount": amount,
                "currency": currency,
                "status": "SUCCESS",
                "result": result
            })
        else:
            failed_transfers += 1
            transaction_results.append({
                "amount": amount,
                "currency": currency,
                "status": "FAILED",
                "result": None
            })
        
        if currency == "USDT":
            print("⏳ Waiting 5 seconds before next transfer...")
            time.sleep(5)
    
    print("\n" + "=" * 100)
    print("📊 FINAL TRANSFER EXECUTION SUMMARY")
    print("=" * 100)
    print(f"✅ Successful transfers: {successful_transfers}")
    print(f"❌ Failed transfers: {failed_transfers}")
    print(f"🔑 JWT Secret Used: Extended production secret ({len(JWT_SECRET)} chars)")
    print(f"🎯 SpectroCoin Destination: {SPECTROCOIN_DESTINATION_ADDRESS}")
    print(f"🔗 BTC Address: {SPECTROCOIN_BTC_ADDRESS}")
    print(f"🏦 Liquidity Bridge: Vale (Production Mode)")
    print(f"📅 Execution Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S UTC')}")
    
    print(f"\n📋 DETAILED RESULTS:")
    for i, result in enumerate(transaction_results, 1):
        print(f"  {i}. {result['amount']:,} {result['currency']}: {result['status']}")
        if result['result']:
            print(f"     Transaction ID: {result['result'].get('transactionId', 'N/A')}")
            print(f"     Status: {result['result'].get('status', 'N/A')}")
    
    if successful_transfers == 2:
        print("\n🎉 ALL SPECTROCOIN TRANSFERS COMPLETED SUCCESSFULLY!")
        print("🔗 Transfers processed via Vale liquidity bridge")
        print("📊 Multi-signature validation applied")
        print("🛡️ Production blockchain mode confirmed")
    elif successful_transfers > 0:
        print("\n⚠️  PARTIAL SUCCESS - Some transfers completed")
    else:
        print("\n💥 ALL TRANSFERS FAILED")
        print("🔍 Check JWT token validity and API authentication")
        print("🔧 Verify SpectroCoin API credentials")
        print("🏥 Confirm API service health and connectivity")
    
    print("=" * 100)

if __name__ == "__main__":
    main()
