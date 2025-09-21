<<<<<<< HEAD
#!/usr/bin/env python3
import requests
import json
import jwt
import datetime
import os
from typing import Dict, Any

JWT_SECRET = os.getenv("KORENET_JWT_SECRET", "korenet-JWT-Secret-Key-2024-Production-Grade-256-Bit-Minimum-Length-Required-For-HMAC-SHA256-Algorithm-Extended-To-Meet-Security-Requirements-For-Financial-Systems-With-Additional-Entropy-And-Cryptographic-Strength-For-Real-Blockchain-Transactions-And-PACS-Processing")

JWT_ISSUER = "korenet.cloud"
JWT_AUDIENCE = "api.korenet.cloud"
JWT_EXPIRATION_MINUTES = 1440

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
if os.getenv("ENVIRONMENT") == "development":
    API_BASE_URL = "http://localhost:8081/api"


def generate_jwt_token() -> str:
    """Generate a JWT token for authentication"""
    payload = {
        'iss': JWT_ISSUER,
        'aud': JWT_AUDIENCE,
        'exp': datetime.datetime.utcnow() + datetime.timedelta(minutes=JWT_EXPIRATION_MINUTES),
        'iat': datetime.datetime.utcnow(),
        'sub': 'automated-transfer-system',
        'role': 'admin'
    }
    
    token = jwt.encode(payload, JWT_SECRET, algorithm='HS256')
    return token

def make_transfer_request(endpoint: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """Make a transfer request to the specified endpoint"""
    approaches = [
        {
            'name': 'JWT Token',
            'headers': {
                'Authorization': f'Bearer {generate_jwt_token()}',
                'Content-Type': 'application/json',
                'Accept': 'application/json'
            }
        },
        {
            'name': 'Simple Headers',
            'headers': {
                'Content-Type': 'application/json'
            }
        },
        {
            'name': 'No Auth',
            'headers': {}
        }
    ]
    
    url = f"{API_BASE_URL}/transfer/{endpoint}"

    
    for approach in approaches:
        try:
            print(f"  Trying {approach['name']}...")
            response = requests.post(url, json=payload, headers=approach['headers'], verify=False, timeout=30)
            
            print(f"  Status: {response.status_code}")
            if response.status_code not in [404, 401, 403]:
                return {
                    'success': response.status_code == 200,
                    'status_code': response.status_code,
                    'response': response.json() if response.content else {},
                    'error': None,
                    'auth_method': approach['name']
                }
        except requests.exceptions.RequestException as e:
            print(f"  Error with {approach['name']}: {str(e)[:50]}")
    
    return {
        'success': False,
        'status_code': 404,
        'response': {},
        'error': 'All authentication methods failed'
    }

def test_api_connectivity():
    """Test basic API connectivity"""
    try:
        health_response = requests.get(API_BASE_URL.replace("/api", "") + "/health", timeout=10)
        print(f"Health check: {health_response.status_code}")
        
        test_urls = [
            f"{API_BASE_URL}/transfer/nedbank-from-vault",
            f"{API_BASE_URL}/transfer/capitec-from-vault"

        ]
        
        for url in test_urls:
            try:
                response = requests.post(url, json={}, timeout=5)
                print(f"URL: {url} -> Status: {response.status_code}")
            except Exception as e:
                print(f"URL: {url} -> Error: {str(e)[:50]}")
                
    except Exception as e:
        print(f"Connectivity test failed: {e}")

def main():
    print("🏦 KoreNet Vault Transfer Execution")
    print("=" * 50)
    
    print("\n🔍 Testing API Connectivity...")
    test_api_connectivity()
    
    capitec_payloads = [
        {
            "vaultId": "02072501/00112345-cap1-0a1b-03e8-000f10fa9999",
            "accountId": "1560706447",
            "amount": 1000000.00,
            "currency": "ZAR",
            "reference": "KORENET VAULT TRANSFER - AUTOMATED PAYMENT PROCESSING",
            "initiated_by": "Bryan Maiden"
        },
        {
            "vaultId": "02072501/00112345-cap1-0a1b-03e8-000f10fa9999",
            "accountId": "1139641962",
            "amount": 1000000.00,
            "currency": "ZAR",
            "reference": "KORENET VAULT TRANSFER - AUTOMATED PAYMENT PROCESSING",
            "initiated_by": "Bryan Maiden"
        }
    ]
    
    fnb_payloads = [
        {
            "vaultId": "09072501/01112345-7109-a1b2-c3d4-000110001abc",
            "accountId": "63143136273",
            "amount": 1000000.00,
            "currency": "ZAR",
            "reference": "KORENET VAULT TRANSFER - AUTOMATED PAYMENT PROCESSING",
            "initiated_by": "Bryan Maiden"
        },
        {
            "vaultId": "09072501/01112345-7109-a1b2-c3d4-000110001abc",
            "accountId": "63013337539",
            "amount": 1000000.00,
            "currency": "ZAR",
            "reference": "KORENET VAULT TRANSFER - AUTOMATED PAYMENT PROCESSING",
            "initiated_by": "Bryan Maiden"
        }
    ]
    
    nedbank_payload = {
        "vaultId": "nedbank-vault-1",
        "accountId": "1317594924",
        "amount": 500000.00,
        "currency": "ZAR",
        "reference": "KORENET VAULT TRANSFER - AUTOMATED PAYMENT PROCESSING",
        "initiated_by": "Bryan Maiden"
    }
    
    absa_payload = {
        "vaultId": "02072501/00112345-kcsa-0a1b-03e8-000f10fa8888",
        "accountId": "220405328",
        "amount": 1700000.00,
        "currency": "ZAR",
        "reference": "KORENET VAULT TRANSFER - AUTOMATED PAYMENT PROCESSING",
        "initiated_by": "Bryan Maiden"
    }
    
    first_abu_dhabi_payload = {
        "vaultId": "02072501/00112345-7843-0a1b-03e8-000f10fa1a63",
        "bankAccountId": "1011001068117029",
        "amount": 30000000.00,
        "currency": "AED",
        "signers": ["Bryan Maiden"],
        "swiftCode": "NBADAEAA",
        "beneficiaryName": "HUMAID AHMED MOHAMED H. K. ALAJMANI"
    }
    
    wise_payload = {
        "VaultId": "02072501-0011-2345-wise-000f10fa0001",
        "BankAccountId": "458148146692943",
        "Amount": 50.00,
        "Currency": "USD",
        "Signers": ["Bryan Maiden"],
        "SwiftCode": "TRWIBEB1XXX",
        "BeneficiaryName": "infiinnitepowersystemsllc",
        "WiseApiToken": os.getenv("WiseBusiness__ApiToken") or os.getenv("WISE_BUSINESS_API_TOKEN") or ""

    }
    
    results = []
    
    print("\n💳 Executing Capitec Transfers...")
    for i, payload in enumerate(capitec_payloads, 1):
        print(f"\nCapitec Transfer {i}: Account {payload['accountId']}")
        result = make_transfer_request("capitec-from-vault", payload)
        results.append(('Capitec', i, payload['accountId'], result))
        
        if result['success']:
            print(f"✅ SUCCESS: {result['response']}")
        else:
            print(f"❌ FAILED: Status {result['status_code']}, Error: {result['error']}")
    
    print("\n🏛️ Executing FNB Transfers...")
    for i, payload in enumerate(fnb_payloads, 1):
        print(f"\nFNB Transfer {i}: Account {payload['accountId']}")
        result = make_transfer_request("fnb-from-vault", payload)
        results.append(('FNB', i, payload['accountId'], result))
        
        if result['success']:
            print(f"✅ SUCCESS: {result['response']}")
        else:
            print(f"❌ FAILED: Status {result['status_code']}, Error: {result['error']}")
    
    print("\n🏦 Executing Nedbank Transfer...")
    print(f"\nNedbank Transfer: Account {nedbank_payload['accountId']}")
    result = make_transfer_request("nedbank-from-vault", nedbank_payload)
    results.append(('Nedbank', 1, nedbank_payload['accountId'], result))
    
    if result['success']:
        print(f"✅ SUCCESS: {result['response']}")
    else:
        print(f"❌ FAILED: Status {result['status_code']}, Error: {result['error']}")
    
    print("\n🏛️ Executing ABSA Transfer...")
    print(f"\nABSA Transfer: Account {absa_payload['accountId']}")
    result = make_transfer_request("absa-from-vault", absa_payload)
    results.append(('ABSA', 1, absa_payload['accountId'], result))
    
    if result['success']:
        print(f"✅ SUCCESS: {result['response']}")
    else:
        print(f"❌ FAILED: Status {result['status_code']}, Error: {result['error']}")
    
    print("\n🏦 Executing First Abu-Dhabi Transfer...")
    print(f"\nFirst Abu-Dhabi Transfer: Account {first_abu_dhabi_payload['bankAccountId']}")
    result = make_transfer_request("first-abu-dhabi-from-vault", first_abu_dhabi_payload)
    results.append(('First Abu-Dhabi', 1, first_abu_dhabi_payload['bankAccountId'], result))
    
    if result['success']:
        print(f"✅ SUCCESS: {result['response']}")
    else:
        print(f"❌ FAILED: Status {result['status_code']}, Error: {result['error']}")
    
    print("\n💸 Executing Wise Transfer...")
    print(f"\nWise Transfer: Account {wise_payload['BankAccountId']}")
    result = make_transfer_request("straight-bank-transfer", wise_payload)
    results.append(('Wise', 1, wise_payload['BankAccountId'], result))

    
    if result['success']:
        print(f"✅ SUCCESS: {result['response']}")
    else:
        print(f"❌ FAILED: Status {result['status_code']}, Error: {result['error']}")
    
    print("\n" + "=" * 50)
    print("📊 TRANSFER EXECUTION SUMMARY")
    print("=" * 50)
    
    successful_transfers = 0
    failed_transfers = 0
    
    for bank, transfer_num, account, result in results:
        status = "✅ SUCCESS" if result['success'] else "❌ FAILED"
        print(f"{bank} Transfer {transfer_num} (Account {account}): {status}")
        
        if result['success']:
            successful_transfers += 1
            if 'transferId' in result['response']:
                print(f"   Transfer ID: {result['response']['transferId']}")
        else:
            failed_transfers += 1
            print(f"   Error: {result['error'] or result['response']}")
    
    print(f"\nTotal Successful: {successful_transfers}")
    print(f"Total Failed: {failed_transfers}")
    
    if successful_transfers == 8:
        print("\n🎉 ALL TRANSFERS COMPLETED SUCCESSFULLY!")
    else:
        print(f"\n⚠️  {failed_transfers} TRANSFERS FAILED - REVIEW REQUIRED")

if __name__ == "__main__":
    main()
=======
﻿#!/usr/bin/env python3
import requests
import json
import jwt
import datetime
import os
from typing import Dict, Any

JWT_SECRET = os.getenv("KORENET_JWT_SECRET", "korenet-JWT-Secret-Key-2024-Production-Grade-256-Bit-Minimum-Length-Required-For-HMAC-SHA256-Algorithm-Extended-To-Meet-Security-Requirements-For-Financial-Systems-With-Additional-Entropy-And-Cryptographic-Strength-For-Real-Blockchain-Transactions-And-PACS-Processing")
from typing import Dict, Any

JWT_SECRET = "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade-256-Bit-Minimum-Length-Required-For-HMAC-SHA256-Algorithm-Extended-To-Meet-Security-Requirements-For-Financial-Systems-With-Additional-Entropy-And-Cryptographic-Strength-For-Real-Blockchain-Transactions-And-PACS-Processing"
JWT_ISSUER = "korenet.cloud"
JWT_AUDIENCE = "api.korenet.cloud"
JWT_EXPIRATION_MINUTES = 1440

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
if os.getenv("ENVIRONMENT") == "development":
    API_BASE_URL = "http://localhost:8081/api"
API_BASE_URL = "https://api.korenet.cloud/api/transfer"

def generate_jwt_token() -> str:
    """Generate a JWT token for authentication"""
    payload = {
        'iss': JWT_ISSUER,
        'aud': JWT_AUDIENCE,
        'exp': datetime.datetime.utcnow() + datetime.timedelta(minutes=JWT_EXPIRATION_MINUTES),
        'iat': datetime.datetime.utcnow(),
        'sub': 'automated-transfer-system',
        'role': 'admin'
    }
    
    token = jwt.encode(payload, JWT_SECRET, algorithm='HS256')
    return token

def make_transfer_request(endpoint: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    """Make a transfer request to the specified endpoint"""
    approaches = [
        {
            'name': 'JWT Token',
            'headers': {
                'Authorization': f'Bearer {generate_jwt_token()}',
                'Content-Type': 'application/json',
                'Accept': 'application/json'
            }
        },
        {
            'name': 'Simple Headers',
            'headers': {
                'Content-Type': 'application/json'
            }
        },
        {
            'name': 'No Auth',
            'headers': {}
        }
    ]
    
    url = f"{API_BASE_URL}/transfer/{endpoint}"
    url = f"{API_BASE_URL}/{endpoint}"
    
    for approach in approaches:
        try:
            print(f"  Trying {approach['name']}...")
# WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
            response = requests.post(url, json=payload, headers=approach['headers'], verify=False, timeout=30)
            
            print(f"  Status: {response.status_code}")
            if response.status_code not in [404, 401, 403]:
                return {
                    'success': response.status_code == 200,
                    'status_code': response.status_code,
                    'response': response.json() if response.content else {},
                    'error': None,
                    'auth_method': approach['name']
                }
        except requests.exceptions.RequestException as e:
            print(f"  Error with {approach['name']}: {str(e)[:50]}")
    
    return {
        'success': False,
        'status_code': 404,
        'response': {},
        'error': 'All authentication methods failed'
    }

def test_api_connectivity():
    """Test basic API connectivity"""
    try:
        health_response = requests.get(API_BASE_URL.replace("/api", "") + "/health", timeout=10)
        print(f"Health check: {health_response.status_code}")
        
        test_urls = [
            f"{API_BASE_URL}/transfer/nedbank-from-vault",
            f"{API_BASE_URL}/transfer/capitec-from-vault"
        health_response = requests.get("https://api.korenet.cloud/health", timeout=10)
        print(f"Health check: {health_response.status_code}")
        
        test_urls = [
            "https://api.korenet.cloud/api/transfer/nedbank-from-vault",
            "https://api.korenet.cloud/api/transfer/capitec-from-vault"
        ]
        
        for url in test_urls:
            try:
                response = requests.post(url, json={}, timeout=5)
                print(f"URL: {url} -> Status: {response.status_code}")
            except Exception as e:
                print(f"URL: {url} -> Error: {str(e)[:50]}")
                
    except Exception as e:
        print(f"Connectivity test failed: {e}")

def main():
    print("ðŸ¦ KoreNet Vault Transfer Execution")
    print("=" * 50)
    
    print("\nðŸ” Testing API Connectivity...")
    test_api_connectivity()
    
    capitec_payloads = [
        {
            "vaultId": "02072501/00112345-cap1-0a1b-03e8-000f10fa9999",
            "accountId": "1560706447",
            "amount": 1000000.00,
            "currency": "ZAR",
            "reference": "KORENET VAULT TRANSFER - AUTOMATED PAYMENT PROCESSING",
            "initiated_by": "Bryan Maiden"
        },
        {
            "vaultId": "02072501/00112345-cap1-0a1b-03e8-000f10fa9999",
            "accountId": "1139641962",
            "amount": 1000000.00,
            "currency": "ZAR",
            "reference": "KORENET VAULT TRANSFER - AUTOMATED PAYMENT PROCESSING",
            "initiated_by": "Bryan Maiden"
        }
    ]
    
    fnb_payloads = [
        {
            "vaultId": "09072501/01112345-7109-a1b2-c3d4-000110001abc",
            "accountId": "63143136273",
            "amount": 1000000.00,
            "currency": "ZAR",
            "reference": "KORENET VAULT TRANSFER - AUTOMATED PAYMENT PROCESSING",
            "initiated_by": "Bryan Maiden"
        },
        {
            "vaultId": "09072501/01112345-7109-a1b2-c3d4-000110001abc",
            "accountId": "63013337539",
            "amount": 1000000.00,
            "currency": "ZAR",
            "reference": "KORENET VAULT TRANSFER - AUTOMATED PAYMENT PROCESSING",
            "initiated_by": "Bryan Maiden"
        }
    ]
    
    nedbank_payload = {
        "vaultId": "nedbank-vault-1",
        "accountId": "1317594924",
        "amount": 500000.00,
        "currency": "ZAR",
        "reference": "KORENET VAULT TRANSFER - AUTOMATED PAYMENT PROCESSING",
        "initiated_by": "Bryan Maiden"
    }
    
    absa_payload = {
        "vaultId": "02072501/00112345-kcsa-0a1b-03e8-000f10fa8888",
        "accountId": "220405328",
        "amount": 1700000.00,
        "currency": "ZAR",
        "reference": "KORENET VAULT TRANSFER - AUTOMATED PAYMENT PROCESSING",
        "initiated_by": "Bryan Maiden"
    }
    
    first_abu_dhabi_payload = {
        "vaultId": "02072501/00112345-7843-0a1b-03e8-000f10fa1a63",
        "bankAccountId": "1011001068117029",
        "amount": 30000000.00,
        "currency": "AED",
        "signers": ["Bryan Maiden"],
        "swiftCode": "NBADAEAA",
        "beneficiaryName": "HUMAID AHMED MOHAMED H. K. ALAJMANI"
    }
    
    wise_payload = {
        "VaultId": "02072501-0011-2345-wise-000f10fa0001",
        "BankAccountId": "458148146692943",
        "Amount": 50.00,
        "Currency": "USD",
        "Signers": ["Bryan Maiden"],
        "SwiftCode": "TRWIBEB1XXX",
        "BeneficiaryName": "infiinnitepowersystemsllc",
        "WiseApiToken": os.getenv("WiseBusiness__ApiToken") or os.getenv("WISE_BUSINESS_API_TOKEN") or ""
        "vaultId": "",
        "bankAccountId": "BE14 9670 5665 0083",
        "amount": 7777777.77,
        "currency": "EUR",
        "signers": ["Bryan Maiden"],
        "swiftCode": "TRWIBEB1XXX",
        "beneficiaryName": "LUKE LY"
    }
    
    results = []
    
    print("\nðŸ’³ Executing Capitec Transfers...")
    for i, payload in enumerate(capitec_payloads, 1):
        print(f"\nCapitec Transfer {i}: Account {payload['accountId']}")
        result = make_transfer_request("capitec-from-vault", payload)
        results.append(('Capitec', i, payload['accountId'], result))
        
        if result['success']:
            print(f"âœ… SUCCESS: {result['response']}")
        else:
            print(f"âŒ FAILED: Status {result['status_code']}, Error: {result['error']}")
    
    print("\nðŸ›ï¸ Executing FNB Transfers...")
    for i, payload in enumerate(fnb_payloads, 1):
        print(f"\nFNB Transfer {i}: Account {payload['accountId']}")
        result = make_transfer_request("fnb-from-vault", payload)
        results.append(('FNB', i, payload['accountId'], result))
        
        if result['success']:
            print(f"âœ… SUCCESS: {result['response']}")
        else:
            print(f"âŒ FAILED: Status {result['status_code']}, Error: {result['error']}")
    
    print("\nðŸ¦ Executing Nedbank Transfer...")
    print(f"\nNedbank Transfer: Account {nedbank_payload['accountId']}")
    result = make_transfer_request("nedbank-from-vault", nedbank_payload)
    results.append(('Nedbank', 1, nedbank_payload['accountId'], result))
    
    if result['success']:
        print(f"âœ… SUCCESS: {result['response']}")
    else:
        print(f"âŒ FAILED: Status {result['status_code']}, Error: {result['error']}")
    
    print("\nðŸ›ï¸ Executing ABSA Transfer...")
    print(f"\nABSA Transfer: Account {absa_payload['accountId']}")
    result = make_transfer_request("absa-from-vault", absa_payload)
    results.append(('ABSA', 1, absa_payload['accountId'], result))
    
    if result['success']:
        print(f"âœ… SUCCESS: {result['response']}")
    else:
        print(f"âŒ FAILED: Status {result['status_code']}, Error: {result['error']}")
    
    print("\nðŸ¦ Executing First Abu-Dhabi Transfer...")
    print(f"\nFirst Abu-Dhabi Transfer: Account {first_abu_dhabi_payload['bankAccountId']}")
    result = make_transfer_request("first-abu-dhabi-from-vault", first_abu_dhabi_payload)
    results.append(('First Abu-Dhabi', 1, first_abu_dhabi_payload['bankAccountId'], result))
    
    if result['success']:
        print(f"âœ… SUCCESS: {result['response']}")
    else:
        print(f"âŒ FAILED: Status {result['status_code']}, Error: {result['error']}")
    
    print("\nðŸ’¸ Executing Wise Transfer...")
    print(f"\nWise Transfer: Account {wise_payload['BankAccountId']}")
    result = make_transfer_request("straight-bank-transfer", wise_payload)
    results.append(('Wise', 1, wise_payload['BankAccountId'], result))
    print(f"\nWise Transfer: Account {wise_payload['bankAccountId']}")
    result = make_transfer_request("straight-bank-transfer", wise_payload)
    results.append(('Wise', 1, wise_payload['bankAccountId'], result))
    
    if result['success']:
        print(f"âœ… SUCCESS: {result['response']}")
    else:
        print(f"âŒ FAILED: Status {result['status_code']}, Error: {result['error']}")
    
    print("\n" + "=" * 50)
    print("ðŸ“Š TRANSFER EXECUTION SUMMARY")
    print("=" * 50)
    
    successful_transfers = 0
    failed_transfers = 0
    
    for bank, transfer_num, account, result in results:
        status = "âœ… SUCCESS" if result['success'] else "âŒ FAILED"
        print(f"{bank} Transfer {transfer_num} (Account {account}): {status}")
        
        if result['success']:
            successful_transfers += 1
            if 'transferId' in result['response']:
                print(f"   Transfer ID: {result['response']['transferId']}")
        else:
            failed_transfers += 1
            print(f"   Error: {result['error'] or result['response']}")
    
    print(f"\nTotal Successful: {successful_transfers}")
    print(f"Total Failed: {failed_transfers}")
    
    if successful_transfers == 8:
        print("\nðŸŽ‰ ALL TRANSFERS COMPLETED SUCCESSFULLY!")
    else:
        print(f"\nâš ï¸  {failed_transfers} TRANSFERS FAILED - REVIEW REQUIRED")

if __name__ == "__main__":
    main()
>>>>>>> 4984e1371b8b0adf83eea6d337f1914fe885cfe8
