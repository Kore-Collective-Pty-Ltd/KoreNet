<<<<<<< HEAD
#!/usr/bin/env python3
import requests
import json
import jwt
import datetime
import uuid

JWT_SECRET = "korenet-JWT-Secret-Key-2024-Production-Grade-256-Bit-Minimum-Length-Required-For-HMAC-SHA256-Algorithm-Extended-To-Meet-Security-Requirements-For-Financial-Systems-With-Additional-Entropy-And-Cryptographic-Strength-For-Real-Blockchain-Transactions-And-PACS-Processing"
JWT_ISSUER = "korenet.cloud"
JWT_AUDIENCE = "api.korenet.cloud"
JWT_EXPIRATION_MINUTES = 1440

def generate_jwt_token():
    payload = {
        'iss': JWT_ISSUER,
        'aud': JWT_AUDIENCE,
        'exp': datetime.datetime.now(datetime.UTC) + datetime.timedelta(minutes=JWT_EXPIRATION_MINUTES),
        'iat': datetime.datetime.now(datetime.UTC),
        'sub': 'automated-transfer-system',
        'role': 'admin'
    }
    return jwt.encode(payload, JWT_SECRET, algorithm='HS256')

def execute_wise_transfer():
    print("🏦 KoreNet Wise Business Transfer - $50 USD to infiinnitepowersystemsllc")
    print("=" * 70)
    
    vault_guid = str(uuid.uuid4())
    print(f"Generated Vault GUID: {vault_guid}")
    
    payload_variants = [
        {
            "name": "Wrapped in request field",
            "payload": {
                "request": {
                    "VaultId": vault_guid,
                    "BankAccountId": "458148146692943",
                    "Amount": 50.00,
                    "Currency": "USD",
                    "Signers": ["Bryan Maiden"],
                    "SwiftCode": "TRWIBEB1XXX",
                    "BeneficiaryName": "infiinnitepowersystemsllc",
                    "WiseApiToken": "9f6cefc1-4302-4d6c-b52e-274fb2337250"
                }
            }
        },
        {
            "name": "Direct payload structure",
            "payload": {
                "VaultId": vault_guid,
                "BankAccountId": "458148146692943",
                "Amount": 50.00,
                "Currency": "USD",
                "Signers": ["Bryan Maiden"],
                "SwiftCode": "TRWIBEB1XXX",
                "BeneficiaryName": "infiinnitepowersystemsllc",
                "WiseApiToken": "9f6cefc1-4302-4d6c-b52e-274fb2337250"
            }
        },
        {
            "name": "Lowercase field names",
            "payload": {
                "vaultId": vault_guid,
                "bankAccountId": "458148146692943",
                "amount": 50.00,
                "currency": "USD",
                "signers": ["Bryan Maiden"],
                "swiftCode": "TRWIBEB1XXX",
                "beneficiaryName": "infiinnitepowersystemsllc",
                "wiseApiToken": "9f6cefc1-4302-4d6c-b52e-274fb2337250"
            }
        }
    ]
    
    headers = {
        'Authorization': f'Bearer {generate_jwt_token()}',
        'Content-Type': 'application/json',
        'Accept': 'application/json'
    }
    
    url = "https://api.korenet.cloud/api/transfer/straight-bank-transfer"
    
    for variant in payload_variants:
        print(f"\n🔄 Testing: {variant['name']}")
        print(f"Payload: {json.dumps(variant['payload'], indent=2)}")
        
        try:
            response = requests.post(url, json=variant['payload'], headers=headers, verify=False, timeout=30)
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
            else:
                try:
                    error_response = response.json()
                    print(f"❌ FAILED: {response.status_code}")
                    print(f"Error Details: {json.dumps(error_response, indent=2)}")
                except:
                    print(f"❌ FAILED: {response.status_code} - {response.text[:200]}")
                    
        except Exception as e:
            print(f"❌ REQUEST ERROR: {str(e)}")
    
    print("\n❌ ALL PAYLOAD VARIANTS FAILED")
    return False

if __name__ == "__main__":
    success = execute_wise_transfer()
    
    if success:
        print("\n🎉 WISE TRANSFER COMPLETED SUCCESSFULLY!")
        print("The $50 USD has been transferred to infiinnitepowersystemsllc via Wise Business API")
    else:
        print("\n⚠️ WISE TRANSFER FAILED - All payload structures rejected by API")
||||||| merged common ancestors

=======

#!/usr/bin/env python3
import requests
import json
import jwt
import datetime
import uuid

JWT_SECRET = "korenet-JWT-Secret-Key-2024-Production-Grade-256-Bit-Minimum-Length-Required-For-HMAC-SHA256-Algorithm-Extended-To-Meet-Security-Requirements-For-Financial-Systems-With-Additional-Entropy-And-Cryptographic-Strength-For-Real-Blockchain-Transactions-And-PACS-Processing"
JWT_ISSUER = "korenet.cloud"
JWT_AUDIENCE = "api.korenet.cloud"
JWT_EXPIRATION_MINUTES = 1440

def generate_jwt_token():
    payload = {
        'iss': JWT_ISSUER,
        'aud': JWT_AUDIENCE,
        'exp': datetime.datetime.now(datetime.UTC) + datetime.timedelta(minutes=JWT_EXPIRATION_MINUTES),
        'iat': datetime.datetime.now(datetime.UTC),
        'sub': 'automated-transfer-system',
        'role': 'admin'
    }
    return jwt.encode(payload, JWT_SECRET, algorithm='HS256')

def execute_wise_transfer():
    print("ðŸ¦ KoreNet Wise Business Transfer - $50 USD to infiinnitepowersystemsllc")
    print("=" * 70)
    
    vault_guid = str(uuid.uuid4())
    print(f"Generated Vault GUID: {vault_guid}")
    
    payload_variants = [
        {
            "name": "Wrapped in request field",
            "payload": {
                "request": {
                    "VaultId": vault_guid,
                    "BankAccountId": "458148146692943",
                    "Amount": 50.00,
                    "Currency": "USD",
                    "Signers": ["Bryan Maiden"],
                    "SwiftCode": "TRWIBEB1XXX",
                    "BeneficiaryName": "infiinnitepowersystemsllc",
                    "WiseApiToken": "9f6cefc1-4302-4d6c-b52e-274fb2337250"
                }
            }
        },
        {
            "name": "Direct payload structure",
            "payload": {
                "VaultId": vault_guid,
                "BankAccountId": "458148146692943",
                "Amount": 50.00,
                "Currency": "USD",
                "Signers": ["Bryan Maiden"],
                "SwiftCode": "TRWIBEB1XXX",
                "BeneficiaryName": "infiinnitepowersystemsllc",
                "WiseApiToken": "9f6cefc1-4302-4d6c-b52e-274fb2337250"
            }
        },
        {
            "name": "Lowercase field names",
            "payload": {
                "vaultId": vault_guid,
                "bankAccountId": "458148146692943",
                "amount": 50.00,
                "currency": "USD",
                "signers": ["Bryan Maiden"],
                "swiftCode": "TRWIBEB1XXX",
                "beneficiaryName": "infiinnitepowersystemsllc",
                "wiseApiToken": "9f6cefc1-4302-4d6c-b52e-274fb2337250"
            }
        }
    ]
    
    headers = {
        'Authorization': f'Bearer {generate_jwt_token()}',
        'Content-Type': 'application/json',
        'Accept': 'application/json'
    }
    
    url = "https://api.korenet.cloud/api/transfer/straight-bank-transfer"
    
    for variant in payload_variants:
        print(f"\nðŸ”„ Testing: {variant['name']}")
        print(f"Payload: {json.dumps(variant['payload'], indent=2)}")
        
        try:
# WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
            response = requests.post(url, json=variant['payload'], headers=headers, verify=False, timeout=30)
            print(f"Status Code: {response.status_code}")
            
            if response.status_code == 200:
                result = response.json()
                print("âœ… TRANSFER SUCCESSFUL!")
                print(f"Transfer ID: {result.get('transferId', 'N/A')}")
                print(f"Status: {result.get('status', 'N/A')}")
                print(f"Amount: ${result.get('amount', 'N/A')} {result.get('currency', 'N/A')}")
                print(f"Destination: {result.get('destination', 'Wise Euro Account')}")
                print(f"Message: {result.get('message', 'N/A')}")
                return True
            else:
                try:
                    error_response = response.json()
                    print(f"âŒ FAILED: {response.status_code}")
                    print(f"Error Details: {json.dumps(error_response, indent=2)}")
                except:
                    print(f"âŒ FAILED: {response.status_code} - {response.text[:200]}")
                    
        except Exception as e:
            print(f"âŒ REQUEST ERROR: {str(e)}")
    
    print("\nâŒ ALL PAYLOAD VARIANTS FAILED")
    return False

if __name__ == "__main__":
    success = execute_wise_transfer()
    
    if success:
        print("\nðŸŽ‰ WISE TRANSFER COMPLETED SUCCESSFULLY!")
        print("The $50 USD has been transferred to infiinnitepowersystemsllc via Wise Business API")
    else:
        print("\nâš ï¸ WISE TRANSFER FAILED - All payload structures rejected by API")

#!/usr/bin/env python3
import requests
import json
import jwt
import datetime
import uuid
import os

JWT_SECRET = os.getenv("KORENET_JWT_SECRET", "")
JWT_ISSUER = "korenet.cloud"
JWT_AUDIENCE = "api.korenet.cloud"
JWT_EXPIRATION_MINUTES = 1440

def generate_jwt_token():
    if not JWT_SECRET:
        return ""
    payload = {
        'iss': JWT_ISSUER,
        'aud': JWT_AUDIENCE,
        'exp': datetime.datetime.now(datetime.UTC) + datetime.timedelta(minutes=JWT_EXPIRATION_MINUTES),
        'iat': datetime.datetime.now(datetime.UTC),
        'sub': 'automated-transfer-system',
        'role': 'admin'
    }
    return jwt.encode(payload, JWT_SECRET, algorithm='HS256')

def execute_wise_transfer():
    print("ðŸ¦ KoreNet Wise Business Transfer - $50 USD to infiinnitepowersystemsllc")
    print("=" * 70)
    
    vault_guid = str(uuid.uuid4())
    print(f"Generated Vault GUID: {vault_guid}")
    
    wise_token_env = os.getenv("WiseBusiness__ApiToken") or os.getenv("WISE_BUSINESS_API_TOKEN") or ""
    payload_variants = [
        {
            "name": "Wrapped in request field",
            "payload": {
                "request": {
                    "VaultId": vault_guid,
                    "BankAccountId": os.getenv("WISE_EURO_ACCOUNT_ID", "458148146692943"),
                    "Amount": 50.00,
                    "Currency": "USD",
                    "Signers": ["Bryan Maiden"],
                    "SwiftCode": "TRWIBEB1XXX",
                    "BeneficiaryName": "infiinnitepowersystemsllc",
                    "WiseApiToken": wise_token_env
                }
            }
        },
        {
            "name": "Direct payload structure",
            "payload": {
                "VaultId": vault_guid,
                "BankAccountId": os.getenv("WISE_EURO_ACCOUNT_ID", "458148146692943"),
                "Amount": 50.00,
                "Currency": "USD",
                "Signers": ["Bryan Maiden"],
                "SwiftCode": "TRWIBEB1XXX",
                "BeneficiaryName": "infiinnitepowersystemsllc",
                "WiseApiToken": wise_token_env
            }
        },
        {
            "name": "Lowercase field names",
            "payload": {
                "vaultId": vault_guid,
                "bankAccountId": os.getenv("WISE_EURO_ACCOUNT_ID", "458148146692943"),
                "amount": 50.00,
                "currency": "USD",
                "signers": ["Bryan Maiden"],
                "swiftCode": "TRWIBEB1XXX",
                "beneficiaryName": "infiinnitepowersystemsllc",
                "wiseApiToken": wise_token_env
            }
        }
    ]
    
    jwt_token = generate_jwt_token()
    headers = {
        'Authorization': f'Bearer {jwt_token}' if jwt_token else "",
        'Content-Type': 'application/json',
        'Accept': 'application/json'
    }
    
    base = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
    if os.getenv("ENVIRONMENT") == "development":
        base = "http://localhost:8081/api/v1"
    url = f"{base}/transfer/straight-bank-transfer"
    
    for variant in payload_variants:
        print(f"\nðŸ”„ Testing: {variant['name']}")
        print(f"Payload: {json.dumps(variant['payload'], indent=2)}")
        
        try:
# WARNING: TLS verification disabled. Remove verify=False and validate certificates or use a proper CA bundle/mTLS.
            response = requests.post(url, json=variant['payload'], headers=headers, verify=False, timeout=30)
            print(f"Status Code: {response.status_code}")
            
            if response.status_code == 200:
                result = response.json()
                print("âœ… TRANSFER SUCCESSFUL!")
                print(f"Transfer ID: {result.get('transferId', 'N/A')}")
                print(f"Status: {result.get('status', 'N/A')}")
                print(f"Amount: ${result.get('amount', 'N/A')} {result.get('currency', 'N/A')}")
                print(f"Destination: {result.get('destination', 'Wise Euro Account')}")
                print(f"Message: {result.get('message', 'N/A')}")
                return True
            else:
                try:
                    error_response = response.json()
                    print(f"âŒ FAILED: {response.status_code}")
                    print(f"Error Details: {json.dumps(error_response, indent=2)}")
                except:
                    print(f"âŒ FAILED: {response.status_code} - {response.text[:200]}")
                    
        except Exception as e:
            print(f"âŒ REQUEST ERROR: {str(e)}")
    
    print("\nâŒ ALL PAYLOAD VARIANTS FAILED")
    return False

if __name__ == "__main__":
    success = execute_wise_transfer()
    
    if success:
        print("\nðŸŽ‰ WISE TRANSFER COMPLETED SUCCESSFULLY!")
        print("The $50 USD has been transferred to infiinnitepowersystemsllc via Wise Business API")
    else:
        print("\nâš ï¸ WISE TRANSFER FAILED - All payload structures rejected by API")
>>>>>>> 4984e1371b8b0adf83eea6d337f1914fe885cfe8
