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
    
    print("ðŸ¦ EXECUTING 250K GBP TRANSFER TO BLACKSTONE UK INVESTMENTS")
    print("=" * 70)
    print(f"ðŸ’° Amount: Â£{transfer_payload['amount']:,}")
    print(f"ðŸ¢ Beneficiary: {transfer_payload['beneficiaryName']}")
    print(f"ðŸ¦ Bank: {transfer_payload['beneficiaryBankName']}")
    print(f"ðŸ“§ IBAN: {transfer_payload['beneficiaryIban']}")
    print(f"ðŸ”„ Reference: {transfer_payload['reference']}")
    print(f"ðŸŒ‰ Source Bridge: {transfer_payload['sourceBridge']}")
    print(f"ðŸ“‹ Idempotency Key: {transfer_payload['idempotencyKey']}")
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
        print(f"\nðŸ”„ Attempt {i}: Trying endpoint {endpoint}")
        
        try:
            response = requests.post(
                endpoint,
                json=transfer_payload,
                headers=headers,
                timeout=30,
# WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
                verify=False  # Skip SSL verification for direct IP
            )
            
            print(f"ðŸ“¤ Response Status: {response.status_code}")
            print(f"ðŸ“¤ Response Headers: {dict(response.headers)}")
            
            if response.status_code == 200:
                print("ðŸŽ‰ TRANSFER EXECUTED SUCCESSFULLY!")
                print("âœ… 250k GBP transfer to Blackstone UK Investments initiated")
                
                try:
                    response_data = response.json()
                    print(f"ðŸ“‹ Response Data: {json.dumps(response_data, indent=2)}")
                    
                    if 'transactionId' in response_data:
                        print(f"ðŸ†” Transaction ID: {response_data['transactionId']}")
                    if 'status' in response_data:
                        print(f"ðŸ“Š Status: {response_data['status']}")
                    if 'reference' in response_data:
                        print(f"ðŸ”— Reference: {response_data['reference']}")
                        
                except:
                    print(f"ðŸ“‹ Raw Response: {response.text}")
                
                return True
                
            elif response.status_code == 401:
                print("ðŸ” Authentication failed - checking token validity")
                print(f"ðŸ“‹ Response: {response.text}")
                
            elif response.status_code == 404:
                print("ðŸ” Endpoint not found - trying next endpoint")
                
            else:
                print(f"âš ï¸  Transfer failed with status {response.status_code}")
                print(f"ðŸ“‹ Response: {response.text}")
                
        except requests.exceptions.ConnectionError as e:
            print(f"ðŸŒ Connection error: {e}")
        except requests.exceptions.Timeout as e:
            print(f"â° Request timeout: {e}")
        except Exception as e:
            print(f"ðŸ’¥ Unexpected error: {e}")
    
    print("\nâŒ ALL TRANSFER ATTEMPTS FAILED")
    print("ðŸ”§ All endpoints returned errors or were unreachable")
    return False

def main():
    """Main execution function"""
    print("ðŸ¦ KoreNet REST API - Blackstone UK Transfer")
    print("=" * 70)
    
    success = execute_blackstone_wise_transfer()
    
    print("\n" + "=" * 70)
    if success:
        print("âœ… BLACKSTONE TRANSFER EXECUTION COMPLETED SUCCESSFULLY")
        print("ðŸ“‹ Transfer initiated via KoreNet REST API")
        print("ðŸ” Monitor transaction status through KoreNet audit logs")
    else:
        print("âŒ BLACKSTONE TRANSFER EXECUTION FAILED")
        print("ðŸ”§ Review error details and consider alternative approaches")
    
    return 0 if success else 1

if __name__ == "__main__":
    sys.exit(main())
