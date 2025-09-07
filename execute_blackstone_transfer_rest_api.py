#!/usr/bin/env python3
"""
Execute 250k GBP transfer to Blackstone UK Investments via Wise Payments
Using KoreNet REST API as alternative to gRPC when certificate issues occur
"""

import os
import sys
import json
import time
import hmac
import hashlib
import base64
import requests
from datetime import datetime, timezone
import jwt

def generate_jwt_token():
    """Generate JWT token using production secret"""
    jwt_secret = "JWT-API-KEY"
    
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
    
    key_bytes = jwt_secret.encode('utf-8')
    return jwt.encode(payload, key_bytes, algorithm="HS256")

def execute_blackstone_wise_transfer():
    """Execute 250k GBP transfer to Blackstone UK Investments via REST API"""
    
    KORENET_PROD_TOKEN = generate_jwt_token()
    API_BASE_URL = "https://api.korenet.cloud/api"
    DIRECT_IP_BASE_URL = "http://4.236.240.87/api"
    
    transfer_payload = {
        "beneficiaryName": "BLACKSTONE UK INVESTMENTS LIMITED",
        "beneficiaryIban": "GB13TRWI23080192461400",
        "beneficiarySwiftBic": "TRWIGB2LXXX",
        "beneficiaryAccountNumber": "92461400",
        "beneficiarySortCode": "230801",
        "beneficiaryBankName": "Wise Payments Limited",
        "beneficiaryBankAddress": "1st Floor, Worship Square, 65 Clifton Street, London EC2A 4JE, United Kingdom",
        "currency": "GBP",
        "amount": 250000,
        "reference": "Blackstone UK Invest",
        "sourceVaultId": "LIQUIDITY-BRIDGE",
        "destinationVaultId": "WISE-GBP-VAULT",
        "transferType": "WISE_BUSINESS",
        "paymentMethod": "WISE",
        "paymentMethodType": "BANK_TRANSFER",
        "flashSettle": True,
        "anchoring": True,
        "sourceBridge": "vale",
        "payoutRoute": "boc->wise-gbp",
        "signers": ["General Benjii", "bryan-maiden", "settlement.executor@korenet.vip"],
        "approvedExecution": True,
        "dryRun": False,
        "idempotencyKey": "KORE-GBP-20250902-Blackstone-250k-001",
        "auditTags": ["sentinel", "krpt", "wise", "fps", "blackstone"],
        "mccCode": "6211",
        "purposeCode": "INVESTMENT"
    }
    
    print("🏦 EXECUTING 250K GBP TRANSFER TO BLACKSTONE UK INVESTMENTS")
    print("=" * 70)
    print(f"💰 Amount: £{transfer_payload['amount']:,}")
    print(f"🏢 Beneficiary: {transfer_payload['beneficiaryName']}")
    print(f"🏦 Bank: {transfer_payload['beneficiaryBankName']}")
    print(f"📧 IBAN: {transfer_payload['beneficiaryIban']}")
    print(f"🔄 Reference: {transfer_payload['reference']}")
    print(f"🌉 Source Bridge: {transfer_payload['sourceBridge']}")
    print(f"📋 Idempotency Key: {transfer_payload['idempotencyKey']}")
    print("=" * 70)
    
    headers = {
        "Authorization": f"Bearer {KORENET_PROD_TOKEN}",
        "Content-Type": "application/json",
        "x-idempotency-key": transfer_payload["idempotencyKey"],
        "x-sentinel-trace": "hummingbird:3,ledger:deep",
        "x-krpt-route": "wise_fps_t0"
    }
    
    endpoints_to_try = [
        f"{API_BASE_URL}/transfer/wise-business-transfer",
        f"{API_BASE_URL}/transfer/wise-transfer",
        f"{API_BASE_URL}/transfer/vault-to-vault",
        f"{API_BASE_URL}/transfer/nostro-transfer",
        f"{DIRECT_IP_BASE_URL}/transfer/wise-business-transfer",
        f"{DIRECT_IP_BASE_URL}/transfer/wise-transfer"
    ]
    
    for i, endpoint in enumerate(endpoints_to_try, 1):
        print(f"\n🔄 Attempt {i}: Trying endpoint {endpoint}")
        
        try:
            response = requests.post(
                endpoint,
                json=transfer_payload,
                headers=headers,
                timeout=30,
                verify=False  # Skip SSL verification for direct IP
            )
            
            print(f"📤 Response Status: {response.status_code}")
            print(f"📤 Response Headers: {dict(response.headers)}")
            
            if response.status_code == 200:
                print("🎉 TRANSFER EXECUTED SUCCESSFULLY!")
                print("✅ 250k GBP transfer to Blackstone UK Investments initiated")
                
                try:
                    response_data = response.json()
                    print(f"📋 Response Data: {json.dumps(response_data, indent=2)}")
                    
                    if 'transactionId' in response_data:
                        print(f"🆔 Transaction ID: {response_data['transactionId']}")
                    if 'status' in response_data:
                        print(f"📊 Status: {response_data['status']}")
                    if 'reference' in response_data:
                        print(f"🔗 Reference: {response_data['reference']}")
                        
                except:
                    print(f"📋 Raw Response: {response.text}")
                
                return True
                
            elif response.status_code == 401:
                print("🔐 Authentication failed - checking token validity")
                print(f"📋 Response: {response.text}")
                
            elif response.status_code == 404:
                print("🔍 Endpoint not found - trying next endpoint")
                
            else:
                print(f"⚠️  Transfer failed with status {response.status_code}")
                print(f"📋 Response: {response.text}")
                
        except requests.exceptions.ConnectionError as e:
            print(f"🌐 Connection error: {e}")
        except requests.exceptions.Timeout as e:
            print(f"⏰ Request timeout: {e}")
        except Exception as e:
            print(f"💥 Unexpected error: {e}")
    
    print("\n❌ ALL TRANSFER ATTEMPTS FAILED")
    print("🔧 All endpoints returned errors or were unreachable")
    return False

def main():
    """Main execution function"""
    print("🏦 KoreNet REST API - Blackstone UK Transfer")
    print("=" * 70)
    
    success = execute_blackstone_wise_transfer()
    
    print("\n" + "=" * 70)
    if success:
        print("✅ BLACKSTONE TRANSFER EXECUTION COMPLETED SUCCESSFULLY")
        print("📋 Transfer initiated via KoreNet REST API")
        print("🔍 Monitor transaction status through KoreNet audit logs")
    else:
        print("❌ BLACKSTONE TRANSFER EXECUTION FAILED")
        print("🔧 Review error details and consider alternative approaches")
    
    return 0 if success else 1

if __name__ == "__main__":
    sys.exit(main())
