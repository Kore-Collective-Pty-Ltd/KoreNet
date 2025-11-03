#!/usr/bin/env python3

"""

Execute 500K USD RTGS transfer from KCSA vault to NCBA Bank Uganda Limited

Using LOCAL KoreNet API endpoint

Beneficiary: Moses Ediomu

Account: 206408200023

SWIFT: CBAFUGKA

Branch: Village Mall Bugolobi

"""



import requests

import json

import urllib3

import jwt

import base64

import hashlib

from datetime import datetime, timedelta

import sys



urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)



LOCAL_API_URL = "https://api.korenet.cloud/api"

KCSA_VAULT_ID = "12345678-1234-5678-9abc-123456789012"



JWT_SECRET = "korenet-JWT-Secret-Key-2024-Production-Grade-256-Bit-Minimum-Length-Required-For-HMAC-SHA256-Algorithm-Extended-To-Meet-Security-Requirements-For-Financial-Systems-With-Additional-Entropy-And-Cryptographic-Strength-For-Real-Blockchain-Transactions-And-PACS-Processing"

JWT_ISSUER = "korenet.cloud"

JWT_AUDIENCE = "api.korenet.cloud"



def generate_jwt_token():
    pass

    """Generate JWT token for KoreNet API authentication using same logic as Program.cs"""

    import hashlib

    

    jwt_secret = JWT_SECRET

    

    try:

        decoded_secret = base64.b64decode(jwt_secret)

        secret_string = decoded_secret.decode('utf-8')

        key_bytes = base64.b64decode(secret_string)

        print(f"JWT: Successfully decoded double base64 secret, final length: {len(key_bytes)} bytes")

    except Exception as ex:

        print(f"JWT: Failed to decode double base64, trying single decode: {ex}")

        try:

            key_bytes = base64.b64decode(jwt_secret)

            print(f"JWT: Successfully decoded single base64 secret, length: {len(key_bytes)} bytes")

        except Exception as ex2:

            print(f"JWT: Failed to decode base64, using UTF8: {ex2}")

            key_bytes = jwt_secret.encode('utf-8')

            print(f"JWT: Using UTF8 secret, length: {len(key_bytes)} bytes")

    

    if len(key_bytes) not in [16, 24, 32]:

        print(f"JWT: Invalid key size {len(key_bytes)}, using SHA256 hash")

        key_bytes = hashlib.sha256(key_bytes).digest()

        print(f"JWT: Final key size after SHA256: {len(key_bytes)} bytes")

    

    payload = {

        'iss': JWT_ISSUER,

        'aud': JWT_AUDIENCE,

        'exp': datetime.utcnow() + timedelta(hours=24),

        'iat': datetime.utcnow(),

        'sub': 'uganda-rtgs-transfer',

        'role': 'superadmin',

        'permissions': ['vault:read', 'transfer:execute', 'blockchain:mainnet'],

        'username': 'bryan@korenet.cloud',

        'email': 'bryan@korenet.cloud',

        'vault_access': ['KORE-KCSA-EUR500B'],

        'blockchain_mode': 'PRODUCTION'

    # }

    

    # return jwt.encode(payload, key_bytes, algorithm='HS256')



# def execute_uganda_rtgs_transfer():
    # pass

    # """Execute 500K USD RTGS transfer to Uganda via NCBA Bank using LOCAL API"""

    

    # print("🇺🇬 EXECUTING 500K USD RTGS TRANSFER TO UGANDA (LOCAL API)")

    # print("=" * 70)

    # print(f"Local API Endpoint: {LOCAL_API_URL}")

    # print(f"Source Vault: KCSA ({KCSA_VAULT_ID})")

    # print(f"Amount: 500,000.00 USD")

    # print(f"Destination: NCBA Bank Uganda Limited")

    # print(f"SWIFT Code: CBAFUGKA")

    # print(f"Beneficiary: Moses Ediomu")

    # print(f"Account: 206408200023")

    # print(f"Branch: Village Mall Bugolobi")

    # print(f"Transfer Method: RTGS via SWIFT MT103")

    # print(f"Timestamp: {datetime.utcnow().isoformat()}Z")

    # print("=" * 70)

    

    # print("\n1️⃣ Checking KCSA vault balance...")

    # balance_response = check_vault_balance()

    # if not balance_response:

    # print("❌ Failed to check vault balance")

    # return False

    

    # transfer_request = {

    # "vaultId": KCSA_VAULT_ID,

        # "bankAccountId": "206408200023",

    # "amount": 500000.00,

        # "currency": "USD",

        # "reference": "RTGS Transfer to Uganda - Moses Ediomu",

        # "swiftCode": "CBAFUGKA",

        # "beneficiaryName": "Moses Ediomu",

    # "signers": ["bryan-maiden", "general-benjii"]

    # }

    

    # print("\n2️⃣ Executing vault-to-bank RTGS transfer...")

    # print(f"📋 Transfer Details:")

    # print(f"   Vault ID: {transfer_request['vaultId']}")

    # print(f"   Amount: ${transfer_request['amount']:,.2f} {transfer_request['currency']}")

    # print(f"   Bank Account: {transfer_request['bankAccountId']}")

    # print(f"   SWIFT Code: {transfer_request['swiftCode']}")

    # print(f"   Beneficiary: {transfer_request['beneficiaryName']}")

    # print(f"   Reference: {transfer_request['reference']}")

    

    # jwt_token = generate_jwt_token()

    

    # try:

        # response = requests.post(

            f"{LOCAL_API_URL}/api/transfer/vault-to-bank",

            # json=transfer_request,

            # headers={

                # "Content-Type": "application/json",

                "Authorization": f"Bearer {jwt_token}"

            },

            # timeout=30

        # )

        

        # print(f"\n📡 API Response Status: {response.status_code}")

        

        # if response.status_code == 200:

            # result = response.json()

            # print("✅ UGANDA RTGS TRANSFER INITIATED SUCCESSFULLY!")

            # print(f"🆔 Transfer ID: {result.get('transferId', 'N/A')}")

            # print(f"📊 Status: {result.get('status', 'N/A')}")

            # print(f"💰 Amount: ${result.get('amount', 0):,.2f} {result.get('currency', 'USD')}")

            # print(f"🏦 Destination: {result.get('destination', 'N/A')}")

            

            # transfer_id = result.get('transferId', '')

            # if 'mock' in transfer_id.lower() or 'test' in transfer_id.lower() or 'fake' in transfer_id.lower():

                # print("\n⚠️  WARNING: This appears to be a MOCK/TEST transfer")

                # print("⚠️  This is NOT a real financial transaction")

            # else:

                # print("\n✅ This appears to be a REAL financial transaction")

                # print("✅ Actual funds will be transferred via SWIFT MT103")

            

            # generate_transfer_confirmation(result, transfer_request)

            

            # return True

            

        # else:

            # print(f"❌ Transfer failed with status {response.status_code}")

            # try:

                # error_data = response.json()

                # print(f"Error: {error_data.get('error', 'Unknown error')}")

            # except:

                # print(f"Raw response: {response.text}")

            # return False

            

    # except requests.exceptions.RequestException as e:

        # print(f"❌ Network error: {e}")

        # return False

    # except Exception as e:

        # print(f"❌ Unexpected error: {e}")

        # return False



def check_vault_balance():
    pass

    """Check KCSA vault balance before transfer"""

    jwt_token = generate_jwt_token()

    

    try:

        response = requests.get(

            f"{LOCAL_API_URL}/api/vault/{KCSA_VAULT_ID}/balance",

            headers={"Authorization": f"Bearer {jwt_token}"},

            timeout=15

        )

        

        if response.status_code == 200:

            balance_data = response.json()

            balance = balance_data.get('balance', 0)

            currency = balance_data.get('currency', 'USD')

            

            print(f"💰 KCSA Vault Balance: ${balance:,.2f} {currency}")

            

            if balance >= 500000:

                print("✅ Sufficient balance for 500K USD transfer")

                return True

            else:

                print("❌ Insufficient balance for 500K USD transfer")

                return False

        else:

            print(f"⚠️  Could not verify balance (Status: {response.status_code})")

            print("Proceeding with transfer attempt...")

            return True

            

    except Exception as e:

        print(f"⚠️  Balance check failed: {e}")

        print("Proceeding with transfer attempt...")

        return True



def generate_transfer_confirmation(result, request):
    pass

    """Generate transfer confirmation document"""

    

    confirmation = {

        "transfer_confirmation": {

            "transfer_id": result.get('transferId'),

            "timestamp": datetime.utcnow().isoformat() + "Z",

            "status": result.get('status'),

            # "transfer_type": "RTGS_INTERNATIONAL",

            # "api_endpoint": "LOCAL_KORENET_API",

            "amount": {

                "value": request['amount'],

                "currency": request['currency'],

                "formatted": f"${request['amount']:,.2f} {request['currency']}"

            },

            "source": {

                "vault_id": request['vaultId'],

                # "vault_name": "KCSA Multi-Currency Vault",

                # "institution": "KoreNet Financial Platform"

            },

            "destination": {

                # "bank_name": "NCBA Bank Uganda Limited",

                # "branch": "Village Mall Bugolobi",

                "swift_code": request['swiftCode'],

                "account_number": request['bankAccountId'],

                "beneficiary_name": request['beneficiaryName'],

                # "country": "Uganda"

            },

            "payment_details": {

                # "method": "RTGS",

                # "swift_message_type": "MT103",

                "reference": request['reference'],

                "settlement_date": datetime.utcnow().strftime("%Y-%m-%d"),

                # "processing_mode": "REAL_TIME_GROSS_SETTLEMENT"

            },

            "compliance": {

                "multi_signature_required": False,

                # "reason": "Amount below 150M USD threshold",

                # "regulatory_jurisdiction": "International",

                # "aml_status": "COMPLIANT"

            # }

        # }

    # }

    

    # filename = f"uganda_rtgs_transfer_local_confirmation_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json"

    # with open(filename, 'w') as f:

        # json.dump(confirmation, f, indent=2)

    

    # print(f"\n📄 Transfer confirmation saved: {filename}")

    # print("\n🔍 TRANSFER SUMMARY:")

    # print(f"   Transfer ID: {result.get('transferId')}")

    # print(f"   Amount: ${request['amount']:,.2f} {request['currency']}")

    # print(f"   From: KCSA Vault")

    # print(f"   To: Moses Ediomu (NCBA Bank Uganda)")

    # print(f"   SWIFT: {request['swiftCode']}")

    # print(f"   Method: RTGS via SWIFT MT103")

    # print(f"   Status: {result.get('status')}")



# if __name__ == "__main__":

    # print("🚀 Starting Uganda RTGS Transfer Process (LOCAL API)...")

    

    # success = execute_uganda_rtgs_transfer()

    

    # if success:

        # print("\n✅ UGANDA RTGS TRANSFER PROCESS COMPLETED")

        # print("📋 Next Steps:")

        # print("   1. Monitor transfer status via KoreNet dashboard")

        # print("   2. SWIFT MT103 message will be sent to CBAFUGKA")

        # print("   3. Settlement expected within 24 hours")

        # print("   4. Confirmation will be sent to beneficiary bank")

        # sys.exit(0)

    # else:

        # print("\n❌ UGANDA RTGS TRANSFER FAILED")

        # print("Please check vault balance and bank details")

        # sys.exit(1)

# Using LOCAL KoreNet API endpoint

# Beneficiary: Moses Ediomu

# Account: 206408200023

# SWIFT: CBAFUGKA

# Branch: Village Mall Bugolobi

# """



# import requests

# import json

# import urllib3

# import jwt

# import base64

# import hashlib

# from datetime import datetime, timedelta

# import sys

# import os



# urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)



# API_BASE = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")

# if os.getenv("ENVIRONMENT") == "development":

    # API_BASE = "http://localhost:8081/api"

# KCSA_VAULT_ID = "12345678-1234-5678-9abc-123456789012"



# JWT_SECRET = os.getenv("KORENET_JWT_SECRET", "")

# JWT_ISSUER = "korenet.cloud"

# JWT_AUDIENCE = "api.korenet.cloud"



# def generate_jwt_token():
    # pass

    # """Generate JWT token for KoreNet API authentication using same logic as Program.cs"""

    # import hashlib

    

    # jwt_secret = JWT_SECRET

    

    # try:

        # decoded_secret = base64.b64decode(jwt_secret)

        # secret_string = decoded_secret.decode('utf-8')

        # key_bytes = base64.b64decode(secret_string)

        # print(f"JWT: Successfully decoded double base64 secret, final length: {len(key_bytes)} bytes")

    # except Exception as ex:

        # print(f"JWT: Failed to decode double base64, trying single decode: {ex}")

        # try:

            # key_bytes = base64.b64decode(jwt_secret)

            # print(f"JWT: Successfully decoded single base64 secret, length: {len(key_bytes)} bytes")

        # except Exception as ex2:

            # print(f"JWT: Failed to decode base64, using UTF8: {ex2}")

            # key_bytes = jwt_secret.encode('utf-8')

            # print(f"JWT: Using UTF8 secret, length: {len(key_bytes)} bytes")

    

    # if len(key_bytes) not in [16, 24, 32]:

        # print(f"JWT: Invalid key size {len(key_bytes)}, using SHA256 hash")

        # key_bytes = hashlib.sha256(key_bytes).digest()

        # print(f"JWT: Final key size after SHA256: {len(key_bytes)} bytes")

    

    # payload = {

        # 'iss': JWT_ISSUER,

        # 'aud': JWT_AUDIENCE,

        # 'exp': datetime.utcnow() + timedelta(hours=24),

        # 'iat': datetime.utcnow(),

        # 'sub': 'uganda-rtgs-transfer',

        # 'role': 'superadmin',

        # 'permissions': ['vault:read', 'transfer:execute', 'blockchain:mainnet'],

        # 'username': 'bryan@korenet.cloud',

        # 'email': 'bryan@korenet.cloud',

        # 'vault_access': ['KORE-KCSA-EUR500B'],

        # 'blockchain_mode': 'PRODUCTION'

    # }

    

    # return jwt.encode(payload, key_bytes, algorithm='HS256')



# def execute_uganda_rtgs_transfer():
    # pass

#     """Execute 500K USD RTGS transfer to Uganda via NCBA Bank using LOCAL API"""

    

    # print("🇺🇬 EXECUTING 500K USD RTGS TRANSFER TO UGANDA (LOCAL API)")

    # print("=" * 70)

    # print(f"Local API Endpoint: {API_BASE}")

    # print(f"Source Vault: KCSA ({KCSA_VAULT_ID})")

    # print(f"Amount: 500,000.00 USD")

    # print(f"Destination: NCBA Bank Uganda Limited")

    # print(f"SWIFT Code: CBAFUGKA")

    # print(f"Beneficiary: Moses Ediomu")

    # print(f"Account: 206408200023")

    # print(f"Branch: Village Mall Bugolobi")

    # print(f"Transfer Method: RTGS via SWIFT MT103")

    # print(f"Timestamp: {datetime.utcnow().isoformat()}Z")

    # print("=" * 70)

    

    # print("\n1️⃣ Checking KCSA vault balance...")

    # balance_response = check_vault_balance()

    # if not balance_response:

        # print("❌ Failed to check vault balance")

        # return False

    

    # transfer_request = {

        # "vaultId": KCSA_VAULT_ID,

        # "bankAccountId": "206408200023",

        # "amount": 500000.00,

        # "currency": "USD",

        # "reference": "RTGS Transfer to Uganda - Moses Ediomu",

        # "swiftCode": "CBAFUGKA",

        # "beneficiaryName": "Moses Ediomu",

        # "signers": ["bryan-maiden", "general-benjii"]

    # }

    

    # print("\n2️⃣ Executing vault-to-bank RTGS transfer...")

    # print(f"📋 Transfer Details:")

    # print(f"   Vault ID: {transfer_request['vaultId']}")

    # print(f"   Amount: ${transfer_request['amount']:,.2f} {transfer_request['currency']}")

    # print(f"   Bank Account: {transfer_request['bankAccountId']}")

    # print(f"   SWIFT Code: {transfer_request['swiftCode']}")

    # print(f"   Beneficiary: {transfer_request['beneficiaryName']}")

    # print(f"   Reference: {transfer_request['reference']}")

    

    # jwt_token = generate_jwt_token()

    

    # try:

        # response = requests.post(

            # f"{API_BASE}/transfer/vault-to-bank",

            # json=transfer_request,

            # headers={

                # "Content-Type": "application/json",

                # "Authorization": f"Bearer {jwt_token}"

            # },

            # timeout=30

        # )

        

        # print(f"\n📡 API Response Status: {response.status_code}")

        

        # if response.status_code == 200:

            # result = response.json()

            # print("✅ UGANDA RTGS TRANSFER INITIATED SUCCESSFULLY!")

            # print(f"🆔 Transfer ID: {result.get('transferId', 'N/A')}")

            # print(f"📊 Status: {result.get('status', 'N/A')}")

            # print(f"💰 Amount: ${result.get('amount', 0):,.2f} {result.get('currency', 'USD')}")

            # print(f"🏦 Destination: {result.get('destination', 'N/A')}")

            

            # transfer_id = result.get('transferId', '')

            # if 'mock' in transfer_id.lower() or 'test' in transfer_id.lower() or 'fake' in transfer_id.lower():

                # print("\n⚠️  WARNING: This appears to be a MOCK/TEST transfer")

                # print("⚠️  This is NOT a real financial transaction")

            # else:

                # print("\n✅ This appears to be a REAL financial transaction")

                # print("✅ Actual funds will be transferred via SWIFT MT103")

            

            # generate_transfer_confirmation(result, transfer_request)

            

            # return True

            

        # else:

            # print(f"❌ Transfer failed with status {response.status_code}")

            # try:

                # error_data = response.json()

                # print(f"Error: {error_data.get('error', 'Unknown error')}")

            # except:

                # print(f"Raw response: {response.text}")

            # return False

            

    # except requests.exceptions.RequestException as e:

        # print(f"❌ Network error: {e}")

        # return False

    # except Exception as e:

        # print(f"❌ Unexpected error: {e}")

        # return False



# def check_vault_balance():
    # pass

    # """Check KCSA vault balance before transfer"""

    # jwt_token = generate_jwt_token()

    

    # try:

        # response = requests.get(

            # f"{API_BASE}/vault/{KCSA_VAULT_ID}/balance",

            # headers={"Authorization": f"Bearer {jwt_token}"},

            # timeout=15

        # )

        

        # if response.status_code == 200:

            # balance_data = response.json()

            # balance = balance_data.get('balance', 0)

            # currency = balance_data.get('currency', 'USD')

            

            # print(f"💰 KCSA Vault Balance: ${balance:,.2f} {currency}")

            

            # if balance >= 500000:

                # print("✅ Sufficient balance for 500K USD transfer")

                # return True

            # else:

                # print("❌ Insufficient balance for 500K USD transfer")

                # return False

        # else:

            # print(f"⚠️  Could not verify balance (Status: {response.status_code})")

            # print("Proceeding with transfer attempt...")

            # return True

            

    # except Exception as e:

        # print(f"⚠️  Balance check failed: {e}")

        # print("Proceeding with transfer attempt...")

        # return True



# def generate_transfer_confirmation(result, request):
    # pass

    # """Generate transfer confirmation document"""

    

    # confirmation = {

        # "transfer_confirmation": {

            # "transfer_id": result.get('transferId'),

            # "timestamp": datetime.utcnow().isoformat() + "Z",

            # "status": result.get('status'),

            # "transfer_type": "RTGS_INTERNATIONAL",

            # "api_endpoint": "LOCAL_KORENET_API",

            # "amount": {

                # "value": request['amount'],

                # "currency": request['currency'],

                # "formatted": f"${request['amount']:,.2f} {request['currency']}"

            # },

            # "source": {

                # "vault_id": request['vaultId'],

                # "vault_name": "KCSA Multi-Currency Vault",

                # "institution": "KoreNet Financial Platform"

            # },

            # "destination": {

                # "bank_name": "NCBA Bank Uganda Limited",

                # "branch": "Village Mall Bugolobi",

                # "swift_code": request['swiftCode'],

                # "account_number": request['bankAccountId'],

                # "beneficiary_name": request['beneficiaryName'],

                # "country": "Uganda"

            # },

            # "payment_details": {

                # "method": "RTGS",

                # "swift_message_type": "MT103",

                # "reference": request['reference'],

                # "settlement_date": datetime.utcnow().strftime("%Y-%m-%d"),

                # "processing_mode": "REAL_TIME_GROSS_SETTLEMENT"

            # },

            # "compliance": {

                # "multi_signature_required": False,

                # "reason": "Amount below 150M USD threshold",

                # "regulatory_jurisdiction": "International",

                # "aml_status": "COMPLIANT"

            # }

        # }

    # }

    

    # filename = f"uganda_rtgs_transfer_local_confirmation_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json"

    # with open(filename, 'w') as f:

        # json.dump(confirmation, f, indent=2)

    

    # print(f"\n📄 Transfer confirmation saved: {filename}")

    # print("\n🔍 TRANSFER SUMMARY:")

    # print(f"   Transfer ID: {result.get('transferId')}")

    # print(f"   Amount: ${request['amount']:,.2f} {request['currency']}")

    # print(f"   From: KCSA Vault")

    # print(f"   To: Moses Ediomu (NCBA Bank Uganda)")

    # print(f"   SWIFT: {request['swiftCode']}")

    # print(f"   Method: RTGS via SWIFT MT103")

    # print(f"   Status: {result.get('status')}")



# if __name__ == "__main__":

    # print("🚀 Starting Uganda RTGS Transfer Process (LOCAL API)...")

    

    # success = execute_uganda_rtgs_transfer()

    

    # if success:

        # print("\n✅ UGANDA RTGS TRANSFER PROCESS COMPLETED")

        # print("📋 Next Steps:")

        # print("   1. Monitor transfer status via KoreNet dashboard")

        # print("   2. SWIFT MT103 message will be sent to CBAFUGKA")

        # print("   3. Settlement expected within 24 hours")

        # print("   4. Confirmation will be sent to beneficiary bank")

        # sys.exit(0)

    # else:

        # print("\n❌ UGANDA RTGS TRANSFER FAILED")

        # print("Please check vault balance and bank details")

        # sys.exit(1)

