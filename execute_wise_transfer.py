<<<<<<< HEAD
#!/usr/bin/env python3
import requests
import json
import jwt
import datetime
import os

JWT_SECRET = "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade-256-Bit-Minimum-Length-Required-For-HMAC-SHA256-Algorithm-Extended-To-Meet-Security-Requirements-For-Financial-Systems-With-Additional-Entropy-And-Cryptographic-Strength-For-Real-Blockchain-Transactions-And-PACS-Processing"
JWT_ISSUER = "korenet.cloud"
JWT_AUDIENCE = "api.korenet.cloud"
JWT_EXPIRATION_MINUTES = 1440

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

def execute_wise_business_transfer():
    """Execute $50 USD transfer to infiinnitepowersystemsllc using Wise Business API"""
    
    transfer_payload = {
        "vaultId": "wise-vault-usd-001",
        "bankAccountId": "458148146692943",  # Euro Account ID provided by user
        "amount": 50.00,
        "currency": "USD",
        "signers": ["Bryan Maiden"],
        "swiftCode": "TRWIBEB1XXX",  # Wise SWIFT code
        "beneficiaryName": "infiinnitepowersystemsllc",
        "wiseApiToken": "9f6cefc1-4302-4d6c-b52e-274fb2337250"  # Include API token in payload
    }
    
    print("🏦 KoreNet Wise Business Transfer Execution")
    print("=" * 50)
    print(f"Amount: ${transfer_payload['amount']} {transfer_payload['currency']}")
    print(f"Recipient: {transfer_payload['beneficiaryName']}")
    print(f"Account ID: {transfer_payload['bankAccountId']}")
    print(f"SWIFT Code: {transfer_payload['swiftCode']}")
    print("=" * 50)
    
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
        }
    ]
    
    url = f"{API_BASE_URL}/straight-bank-transfer"
    
    for approach in approaches:
        try:
            print(f"\n🔐 Trying {approach['name']} authentication...")
            response = requests.post(url, json=transfer_payload, headers=approach['headers'], verify=False, timeout=30)
            
            print(f"Status Code: {response.status_code}")
            
            if response.status_code == 200:
                result = response.json()
                print("✅ TRANSFER SUCCESSFUL!")
                print(f"Transfer ID: {result.get('transferId', 'N/A')}")
                print(f"Status: {result.get('status', 'N/A')}")
                print(f"Amount: ${result.get('amount', 'N/A')} {result.get('currency', 'N/A')}")
                print(f"Destination: {result.get('destination', 'Wise Euro Account')}")
                print(f"Message: {result.get('message', 'N/A')}")
                return True
            elif response.status_code == 400:
                error_response = response.json() if response.content else {}
                print(f"❌ TRANSFER FAILED - Bad Request")
                print(f"Error: {error_response.get('error', 'Unknown error')}")
            elif response.status_code == 401:
                print(f"❌ AUTHENTICATION FAILED - Unauthorized")
            elif response.status_code == 404:
                print(f"❌ ENDPOINT NOT FOUND - API may not be running")
            else:
                print(f"❌ UNEXPECTED STATUS: {response.status_code}")
                if response.content:
                    print(f"Response: {response.text[:200]}")
                    
        except requests.exceptions.RequestException as e:
            print(f"❌ REQUEST ERROR with {approach['name']}: {str(e)}")
    
    print("\n❌ ALL AUTHENTICATION METHODS FAILED")
    return False

def test_api_connectivity():
    """Test if the KoreNet API is accessible"""
    try:
        print("\n🔍 Testing API connectivity...")
        health_response = requests.get("https://api.korenet.cloud/health", timeout=10, verify=False)
        print(f"Health check: {health_response.status_code}")
        
        if health_response.status_code == 200:
            print("✅ API is accessible")
            return True
        else:
            print("⚠️ API health check returned non-200 status")
            return False
            
    except Exception as e:
        print(f"❌ API connectivity test failed: {e}")
        return False

if __name__ == "__main__":
    print("Starting Wise Business Transfer for infiinnitepowersystemsllc...")
    
    if test_api_connectivity():
        success = execute_wise_business_transfer()
        
        if success:
            print("\n🎉 TRANSFER COMPLETED SUCCESSFULLY!")
            print("The $50 USD has been transferred to infiinnitepowersystemsllc via Wise Business API")
        else:
            print("\n⚠️ TRANSFER FAILED - Please check API configuration and credentials")
    else:
        print("\n❌ Cannot connect to KoreNet API - Transfer aborted")
||||||| merged common ancestors
=======
#!/usr/bin/env python3
import requests
import json
import jwt
import datetime
import os

JWT_SECRET = os.getenv("KORENET_JWT_SECRET", "")
JWT_ISSUER = "korenet.cloud"
JWT_AUDIENCE = "api.korenet.cloud"
JWT_EXPIRATION_MINUTES = 1440

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
if os.getenv("ENVIRONMENT") == "development":
    API_BASE_URL = "http://localhost:8081/api/v1"

def generate_jwt_token() -> str:
    """Generate a JWT token for authentication"""
    if not JWT_SECRET:
        return ""
    payload = {
        'iss': JWT_ISSUER,
        'aud': JWT_AUDIENCE,
        'exp': datetime.datetime.utcnow() + datetime.timedelta(minutes=JWT_EXPIRATION_MINUTES),
        'iat': datetime.datetime.utcnow(),
        'sub': 'automated-transfer-system',
        'role': 'admin'
    }
    return jwt.encode(payload, JWT_SECRET, algorithm='HS256')

def execute_wise_business_transfer():
    """Execute $50 USD transfer to infiinnitepowersystemsllc using Wise Business API"""
    
    transfer_payload = {
        "vaultId": "wise-vault-usd-001",
        "bankAccountId": os.getenv("WISE_EURO_ACCOUNT_ID", "458148146692943"),
        "amount": 50.00,
        "currency": "USD",
        "signers": ["Bryan Maiden"],
        "swiftCode": "TRWIBEB1XXX",
        "beneficiaryName": "infiinnitepowersystemsllc",
        "wiseApiToken": os.getenv("WiseBusiness__ApiToken") or os.getenv("WISE_BUSINESS_API_TOKEN") or ""
    }
    
    print("🏦 KoreNet Wise Business Transfer Execution")
    print("=" * 50)
    print(f"Amount: ${transfer_payload['amount']} {transfer_payload['currency']}")
    print(f"Recipient: {transfer_payload['beneficiaryName']}")
    print(f"Account ID: {transfer_payload['bankAccountId']}")
    print(f"SWIFT Code: {transfer_payload['swiftCode']}")
    print("=" * 50)
    
    jwt_token = generate_jwt_token()
    approaches = [
        {
            'name': 'JWT Token',
            'headers': {
                'Authorization': f'Bearer {jwt_token}',
                'Content-Type': 'application/json',
                'Accept': 'application/json'
            }
        } if jwt_token else None,
        {
            'name': 'Simple Headers',
            'headers': {
                'Content-Type': 'application/json'
            }
        }
    ]
    approaches = [a for a in approaches if a]
    
    url = f"{API_BASE_URL}/transfer/straight-bank-transfer"
    
    for approach in approaches:
        try:
            print(f"\n🔐 Trying {approach['name']} authentication...")
            response = requests.post(url, json=transfer_payload, headers=approach['headers'], verify=False, timeout=30)
            
            print(f"Status Code: {response.status_code}")
            
            if response.status_code == 200:
                result = response.json()
                print("✅ TRANSFER SUCCESSFUL!")
                print(f"Transfer ID: {result.get('transferId', 'N/A')}")
                print(f"Status: {result.get('status', 'N/A')}")
                print(f"Amount: ${result.get('amount', 'N/A')} {result.get('currency', 'N/A')}")
                print(f"Destination: {result.get('destination', 'Wise Euro Account')}")
                print(f"Message: {result.get('message', 'N/A')}")
                return True
            elif response.status_code == 400:
                error_response = response.json() if response.content else {}
                print(f"❌ TRANSFER FAILED - Bad Request")
                print(f"Error: {error_response.get('error', 'Unknown error')}")
            elif response.status_code == 401:
                print(f"❌ AUTHENTICATION FAILED - Unauthorized")
            elif response.status_code == 404:
                print(f"❌ ENDPOINT NOT FOUND - API may not be running")
            else:
                print(f"❌ UNEXPECTED STATUS: {response.status_code}")
                if response.content:
                    print(f"Response: {response.text[:200]}")
                    
        except requests.exceptions.RequestException as e:
            print(f"❌ REQUEST ERROR with {approach['name']}: {str(e)}")
    
    print("\n❌ ALL AUTHENTICATION METHODS FAILED")
    return False

def test_api_connectivity():
    """Test if the KoreNet API is accessible"""
    try:
        print("\n🔍 Testing API connectivity...")
        health_response = requests.get(API_BASE_URL.replace("/api","") + "/health", timeout=10, verify=False)
        print(f"Health check: {health_response.status_code}")
        
        if health_response.status_code == 200:
            print("✅ API is accessible")
            return True
        else:
            print("⚠️ API health check returned non-200 status")
            return False
            
    except Exception as e:
        print(f"❌ API connectivity test failed: {e}")
        return False

if __name__ == "__main__":
    print("Starting Wise Business Transfer for infiinnitepowersystemsllc...")
    
    if test_api_connectivity():
        success = execute_wise_business_transfer()
        
        if success:
            print("\n🎉 TRANSFER COMPLETED SUCCESSFULLY!")
            print("The $50 USD has been transferred to infiinnitepowersystemsllc via Wise Business API")
        else:
            print("\n⚠️ TRANSFER FAILED - Please check API configuration and credentials")
    else:
        print("\n❌ Cannot connect to KoreNet API - Transfer aborted")
>>>>>>> origin/main
