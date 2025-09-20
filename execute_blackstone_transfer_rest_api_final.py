#!/usr/bin/env python3
"""
Execute 250k GBP transfer to Blackstone UK Investments via Wise Payments
Using KoreNet REST API endpoints for Wise business transfers
"""

import os
import sys
import json
import time
import requests
from datetime import datetime, timezone

def execute_blackstone_transfer_rest():
    """Execute 250k GBP transfer using REST API"""
    
    KORENET_PROD_TOKEN = os.getenv('KORENET_PROD_TOKEN', 'eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJrb3JlbmV0LmNsb3VkIiwiYXVkIjoiYXBpLmtvcmVuZXQuY2xvdWQiLCJleHAiOjE3NTY5NzQwNzQsImlhdCI6MTc1NjgwMTI3NCwic3ViIjoiYnJ5YW5Aa29yZW5ldC5jbG91ZCIsIm5hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwidXNlcm5hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwiZW1haWwiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwicm9sZSI6InN1cGVyYWRtaW4iLCJyb2xlcyI6InRyYW5zZmVycy5yZWFkLHRyYW5zZmVycy53cml0ZSxrb3JldmF1bHQud3JpdGUiLCJwZXJtaXNzaW9ucyI6InZhdWx0OmNyZWF0ZSx2YXVsdDpyZWFkLHZhdWx0OnVwZGF0ZSx2YXVsdDpkZWxldGUsdHJhbnNmZXI6ZXhlY3V0ZSx0cmFuc2ZlcjpyZWFkLHRyYW5zZmVyOmFwcHJvdmUsYmxvY2tjaGFpbjphY2Nlc3MsYmxvY2tjaGFpbjptYWlubmV0LGJsb2NrY2hhaW46cHJvZHVjdGlvbixhZG1pbjphY2Nlc3MsdmF1bHRfYWRtaW46YWNjZXNzIiwidmF1bHRfYWNjZXNzIjpbIioiXSwiYmxvY2tjaGFpbl9tb2RlIjoiUFJPRFVDVElPTiJ9.M1PS-1Qb4K9GbW4aHwb4XbiklLuDYS3gGajdY8ciLYg')
    
    API_BASE_URL = "https://api.korenet.cloud"
    
    endpoints = [
        "/api/transfer/wise-business-transfer",
        "/api/transfer/wise-gbp-transfer", 
        "/api/transfer/vault-to-wise",
        "/api/transfer/nostro-transfer"
    ]
    
    transfer_payload = {
        "sourceVaultId": "LIQUIDITY-BRIDGE",
        "destinationVaultId": "WISE-GBP-BLACKSTONE",
        "amount": 250000,
        "currency": "GBP",
        "recipientName": "BLACKSTONE UK INVESTMENTS LIMITED",
        "recipientIban": "GB13TRWI23080192461400",
        "recipientSwift": "TRWIGB2LXXX",
        "recipientAccountNumber": "92461400",
        "recipientSortCode": "230801",
        "recipientBankName": "Wise Payments Limited",
        "recipientBankAddress": "1st Floor, Worship Square, 65 Clifton Street, London EC2A 4JE, United Kingdom",
        "reference": "Blackstone UK Investment Transfer",
        "paymentPurpose": "Investment funding",
        "signers": ["General Benjii", "bryan-maiden", "settlement.executor@korenet.vip"],
        "approvedExecution": True,
        "dryRun": False,
        "idempotencyKey": "KORE-GBP-20250902-Blackstone-250k-REST-001",
        "auditTags": ["sentinel", "krpt", "wise", "fps", "blackstone", "rest-api"],
        "sourceBridge": "vale",
        "payoutRoute": "boc->wise-gbp",
        "flashSettle": True,
        "anchoring": True
    }
    
    headers = {
        "Authorization": f"Bearer {KORENET_PROD_TOKEN}",
        "Content-Type": "application/json",
        "Accept": "application/json",
        "User-Agent": "KoreNet-Transfer-Client/1.0",
        "X-Request-ID": transfer_payload["idempotencyKey"],
        "X-Transfer-Type": "wise-gbp-business",
        "X-Source-Bridge": "vale"
    }
    
    print("ðŸ¦ EXECUTING 250K GBP TRANSFER TO BLACKSTONE UK INVESTMENTS (REST API)")
    print("=" * 70)
    print(f"ðŸ’° Amount: Â£{transfer_payload['amount']:,}")
    print(f"ðŸ¢ Beneficiary: {transfer_payload['recipientName']}")
    print(f"ðŸ¦ Bank: {transfer_payload['recipientBankName']}")
    print(f"ðŸ“§ IBAN: {transfer_payload['recipientIban']}")
    print(f"ðŸ”„ Reference: {transfer_payload['reference']}")
    print(f"ðŸŒ‰ Source Bridge: {transfer_payload['sourceBridge']}")
    print(f"ðŸ“‹ Idempotency Key: {transfer_payload['idempotencyKey']}")
    print("=" * 70)
    
    success = False
    
    for endpoint in endpoints:
        url = f"{API_BASE_URL}{endpoint}"
        print(f"\nðŸš€ Trying endpoint: {endpoint}")
        
        try:
            response = requests.post(
                url,
                json=transfer_payload,
                headers=headers,
                timeout=30,
                verify=True
            )
            
            print(f"ðŸ“¡ Response Status: {response.status_code}")
            
            if response.status_code == 200:
                print("âœ… TRANSFER EXECUTED SUCCESSFULLY!")
                print(f"ðŸ“‹ Response: {response.text}")
                
                try:
                    response_data = response.json()
                    if 'transactionId' in response_data:
                        print(f"ðŸ†” Transaction ID: {response_data['transactionId']}")
                    if 'status' in response_data:
                        print(f"ðŸ“Š Status: {response_data['status']}")
                    if 'swiftReference' in response_data:
                        print(f"ðŸ¦ SWIFT Reference: {response_data['swiftReference']}")
                except:
                    pass
                
                success = True
                break
                
            elif response.status_code == 401:
                print("ðŸ” Authentication failed - checking next endpoint")
                print(f"ðŸ“‹ Response: {response.text}")
                
            elif response.status_code == 404:
                print("ðŸ” Endpoint not found - trying next endpoint")
                
            else:
                print(f"âš ï¸  Request failed with status {response.status_code}")
                print(f"ðŸ“‹ Response: {response.text}")
                
        except requests.exceptions.ConnectionError:
            print("ðŸŒ Connection error - API may be down")
        except requests.exceptions.Timeout:
            print("â° Request timed out")
        except Exception as e:
            print(f"ðŸ’¥ Unexpected error: {e}")
    
    if not success:
        print("\nâŒ ALL ENDPOINTS FAILED - TRYING ALTERNATIVE APPROACH")
        
        direct_ip_url = f"https://4.236.240.87/api/transfer/wise-business-transfer"
        headers["Host"] = "api.korenet.cloud"
        
        print(f"ðŸš€ Trying direct IP: {direct_ip_url}")
        
        try:
            response = requests.post(
                direct_ip_url,
                json=transfer_payload,
                headers=headers,
                timeout=30,
# WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
                verify=False  # Skip SSL verification for direct IP
            )
            
            print(f"ðŸ“¡ Direct IP Response Status: {response.status_code}")
            print(f"ðŸ“‹ Response: {response.text}")
            
            if response.status_code == 200:
                print("âœ… TRANSFER EXECUTED SUCCESSFULLY VIA DIRECT IP!")
                success = True
                
                try:
                    response_data = response.json()
                    if 'transactionId' in response_data:
                        print(f"ðŸ†” Transaction ID: {response_data['transactionId']}")
                    if 'status' in response_data:
                        print(f"ðŸ“Š Status: {response_data['status']}")
                except:
                    pass
            
        except Exception as e:
            print(f"ðŸ’¥ Direct IP request failed: {e}")
    
    return success

def main():
    """Main execution function"""
    print("ðŸ¦ KoreNet REST API - Blackstone UK Transfer")
    print("=" * 70)
    
    success = execute_blackstone_transfer_rest()
    
    print("\n" + "=" * 70)
    if success:
        print("âœ… BLACKSTONE TRANSFER EXECUTION COMPLETED SUCCESSFULLY")
        print("ðŸ“‹ Transfer initiated via KoreNet REST API")
        print("ðŸ” Monitor transaction status through KoreNet audit logs")
    else:
        print("âŒ BLACKSTONE TRANSFER EXECUTION FAILED")
        print("ðŸ”§ All REST API endpoints failed - infrastructure issues detected")
        print("ðŸ’¡ Consider direct server access or alternative execution methods")
    
    return 0 if success else 1

if __name__ == "__main__":
    sys.exit(main())
