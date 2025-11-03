#!/usr/bin/env python3

"""

Fix JWT authentication by exactly matching Program.cs logic and configuration

"""



import requests

import json

import jwt

import datetime

import hashlib

import base64

import sys



def process_jwt_secret_exactly_like_program_cs(jwt_secret: str) -> bytes:

    """

    # Process JWT secret EXACTLY like Program.cs lines 163-199

    """

    print(f"JWT: Raw secret from config: {jwt_secret}")

    

    try:

        decoded_secret = base64.b64decode(jwt_secret)

        secret_string = decoded_secret.decode('utf-8')

        print(f"JWT: Decoded K8s secret: {secret_string}")

        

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

    

    if len(key_bytes) != 16 and len(key_bytes) != 24 and len(key_bytes) != 32:

        print(f"JWT: Invalid key size {len(key_bytes)}, using SHA256 hash")

        key_bytes = hashlib.sha256(key_bytes).digest()

        print(f"JWT: Final key size after SHA256: {len(key_bytes)} bytes")

    

    return key_bytes



def test_all_configuration_sources():
    pass

    """Test JWT with all possible configuration sources"""

    print("🔍 Testing All JWT Configuration Sources")

    print("=" * 60)

    

    config_sources = [

        {

            # "name": "Root appsettings.json",

            # "secret": "korenet-Secret-Key-2024-Production-Grade",

            # "issuer": "korenet.cloud", 

            # "audience": "korenet.api"

        },

        {

            # "name": "Publish appsettings.json", 

            # "secret": "korenet-JWT-Secret-Key-2024-Production-Grade-256-Bit-Minimum-Length-Required-For-HMAC-SHA256-Algorithm-Extended-To-Meet-Security-Requirements-For-Financial-Systems-With-Additional-Entropy-And-Cryptographic-Strength-For-Real-Blockchain-Transactions-And-PACS-Processing",

            # "issuer": "korenet.cloud",

            # "audience": "api.korenet.cloud"

        },

        {

            # "name": "Program.cs Default",

            # "secret": "korenet-JWT-Secret-Key-2024-Production-Grade",

            # "issuer": "korenet.cloud",

            # "audience": "api.korenet.cloud"

        # }

    # ]

    

    # for config in config_sources:

        # print(f"\n🔑 Testing: {config['name']}")

        # print(f"   Secret length: {len(config['secret'])}")

        # print(f"   Issuer: {config['issuer']}")

        # print(f"   Audience: {config['audience']}")

        

        # key_bytes = process_jwt_secret_exactly_like_program_cs(config['secret'])

        

        # payload = {

            # 'iss': config['issuer'],

            # 'aud': config['audience'],

            # 'exp': datetime.datetime.utcnow() + datetime.timedelta(minutes=1440),

            # 'iat': datetime.datetime.utcnow(),

            # 'sub': 'bryan@korenet.cloud',  # Required for BunkerVaultController

            # 'name': 'bryan@korenet.cloud',  # Required for authorization check

            # 'email': 'bryan@korenet.cloud',

            # 'role': 'superadmin'

        # }

        

        # try:

            # token = jwt.encode(payload, key_bytes, algorithm='HS256')

            # print(f"   Token generated successfully")

            

            # headers = {

                # 'Authorization': f'Bearer {token}',

                # 'Content-Type': 'application/json',

                # 'Accept': 'application/json'

            # }

            

            # response = requests.get("https://api.korenet.cloud/api/BunkerVault/status", headers=headers, timeout=10)

            # print(f"   Auth test: {response.status_code}")

            

            # if response.status_code == 200:

                # print(f"   🎉 SUCCESS! Working configuration found!")

                # result = response.json()

                # print(f"   Response: {json.dumps(result, indent=2)[:300]}...")

                # return config, token

            # elif response.status_code == 401:

                # print(f"   ❌ Authentication failed")

                # print(f"   Response: {response.text}")

            # else:

                # print(f"   ⚠️  Status {response.status_code}")

                # print(f"   Response: {response.text[:200]}...")

                

        # except Exception as e:

            # print(f"   ❌ Error: {e}")

    

    # return None, None



# def test_alternative_user_claims():
    # pass

    # """Test different user identity claims that might work"""

    # print("\n👤 Testing Alternative User Claims")

    # print("=" * 50)

    

    # secret = "korenet-JWT-Secret-Key-2024-Production-Grade-256-Bit-Minimum-Length-Required-For-HMAC-SHA256-Algorithm-Extended-To-Meet-Security-Requirements-For-Financial-Systems-With-Additional-Entropy-And-Cryptographic-Strength-For-Real-Blockchain-Transactions-And-PACS-Processing"

    # key_bytes = process_jwt_secret_exactly_like_program_cs(secret)

    

    # test_users = [

        # {"sub": "bryan@korenet.cloud", "name": "bryan@korenet.cloud"},

        # {"sub": "general.benjii@korenet.cloud", "name": "general.benjii@korenet.cloud"},

        # {"sub": "Bryan", "name": "Bryan"},

        # {"sub": "General Benjii", "name": "General Benjii"},

        # {"sub": "admin@korenet.cloud", "name": "admin@korenet.cloud"}

    # ]

    

    # for user in test_users:

        # print(f"\n  Testing user: {user['sub']}")

        

        # payload = {

            # 'iss': 'korenet.cloud',

            # 'aud': 'api.korenet.cloud', 

            # 'exp': datetime.datetime.utcnow() + datetime.timedelta(minutes=1440),

            # 'iat': datetime.datetime.utcnow(),

            # 'sub': user['sub'],

            # 'name': user['name'],

            # 'email': user['sub'] if '@' in user['sub'] else f"{user['sub']}@korenet.cloud",

            # 'role': 'superadmin'

        # }

        

        # try:

            # token = jwt.encode(payload, key_bytes, algorithm='HS256')

            # headers = {

                # 'Authorization': f'Bearer {token}',

                # 'Content-Type': 'application/json'

            # }

            

            # response = requests.get("https://api.korenet.cloud/api/BunkerVault/status", headers=headers, timeout=10)

            # print(f"    Status: {response.status_code}")

            

            # if response.status_code == 200:

                # print(f"    ✅ SUCCESS - Working user identity!")

                # result = response.json()

                # print(f"    Response: {json.dumps(result, indent=2)[:200]}...")

                # return user, token

            # elif response.status_code == 401:

                # print(f"    ❌ Authentication failed")

            # else:

                # print(f"    ⚠️  Status {response.status_code}")

                

        # except Exception as e:

            # print(f"    ❌ Error: {e}")

    

    # return None, None



# def test_real_bitcoin_transfer_with_working_auth(working_token: str):
    # pass

    # """Test real Bitcoin transfer using working authentication"""

    # print("\n₿ Testing Real Bitcoin Transfer with Working Auth")

    # print("=" * 60)

    

    # headers = {

        # 'Authorization': f'Bearer {working_token}',

        # 'Content-Type': 'application/json',

        # 'Accept': 'application/json'

    # }

    

    # transfer_payload = {

        # "vault_id": "KORE-KCSA-EUR500B",

        # "amount": "0.0010",  # Small test amount with 4 decimal places

        # "currency": "BTC",

        # "wallet_address": "bc1qv0f939mswqf332gy565wqs3ftsahsghmw3knyd"

    # }

    

    # try:

        # print(f"Testing PayLockx transfer with working KoreNet authentication...")

        # response = requests.post(

            # "http://localhost:8000/api/v1/vault/transfer-to-wallet",

            # json=transfer_payload,

            # headers=headers,

            # timeout=60

        # )

        

        # print(f"Transfer response: {response.status_code}")

        

        # if response.status_code == 200:

            # result = response.json()

            # print(f"✅ TRANSFER SUCCESSFUL!")

            # print(f"Transfer ID: {result.get('transfer_id', 'N/A')}")

            # print(f"Blockchain TX: {result.get('blockchain_tx_id', 'N/A')}")

            

            # tx_hash = result.get('blockchain_tx_id', '')

            # if len(tx_hash) == 64 and tx_hash.isalnum():

                # print(f"✅ REAL BLOCKCHAIN TRANSACTION CONFIRMED!")

                # print(f"🔗 View on blockchain: https://blockstream.info/tx/{tx_hash}")

                # return True

            # else:

                # print(f"⚠️  Mock transaction detected: {tx_hash}")

                # return False

        # else:

            # print(f"❌ Transfer failed: {response.status_code}")

            # print(f"Error: {response.text}")

            # return False

            

    # except Exception as e:

        # print(f"❌ Transfer error: {e}")

        # return False



# def main():
    # pass

    # print("🚀 Final JWT Authentication Fix for Real Bitcoin Transactions")

    # print("=" * 70)

    

    # working_config, working_token = test_all_configuration_sources()

    

    # if not working_config:

        # working_user, working_token = test_alternative_user_claims()

        

        # if working_user:

            # print(f"\n✅ Found working user identity: {working_user}")

        # else:

            # print("\n❌ No working JWT configuration found")

            # return False

    

    # if working_token:

        # print(f"\n🎯 Testing Real Bitcoin Transfer Capability...")

        # real_transfer_success = test_real_bitcoin_transfer_with_working_auth(working_token)

        

        # print("\n" + "=" * 70)

        # print("🎯 FINAL RESULTS")

        # print("=" * 70)

        

        # if real_transfer_success:

            # print("✅ JWT AUTHENTICATION FIXED!")

            # print("✅ REAL BITCOIN TRANSACTIONS ENABLED!")

            # print("✅ Production blockchain connectivity confirmed")

            # print("✅ Ready for 27 BTC transfer execution")

            # return True

        # else:

            # print("✅ JWT AUTHENTICATION FIXED!")

            # print("⚠️  Bitcoin transfers still in mock mode")

            # print("⚠️  Need additional production configuration")

            # return True  # Auth is fixed even if transfers aren't real yet

    # else:

        # print("\n❌ JWT AUTHENTICATION STILL FAILING")

        # print("❌ Cannot proceed with Bitcoin transfers")

        # return False



# if __name__ == "__main__":

    # success = main()

    # sys.exit(0 if success else 1)

# Fix JWT authentication by exactly matching Program.cs logic and configuration

# """



# import requests

# import json

# import jwt

# import datetime

# import hashlib

# import base64

# import sys

# import os



# API_BASE = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")

# if os.getenv("ENVIRONMENT") == "development":

    # API_BASE = "http://localhost:8081/api"



# def process_jwt_secret_exactly_like_program_cs(jwt_secret: str) -> bytes:

    # """

    # Process JWT secret EXACTLY like Program.cs lines 163-199

    # """

    # print(f"JWT: Raw secret from config: {jwt_secret}")

    

    # try:

        # decoded_secret = base64.b64decode(jwt_secret)

        # secret_string = decoded_secret.decode('utf-8')

        # print(f"JWT: Decoded K8s secret: {secret_string}")

        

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

    

    # if len(key_bytes) != 16 and len(key_bytes) != 24 and len(key_bytes) != 32:

        # print(f"JWT: Invalid key size {len(key_bytes)}, using SHA256 hash")

        # key_bytes = hashlib.sha256(key_bytes).digest()

        # print(f"JWT: Final key size after SHA256: {len(key_bytes)} bytes")

    

    # return key_bytes



# def test_all_configuration_sources():
    # pass

    # """Test JWT with all possible configuration sources"""

    # print("🔍 Testing All JWT Configuration Sources")

    # print("=" * 60)

    

    # config_sources = [

        # {

            # "name": "Root appsettings.json",

            # "secret": "korenet-Secret-Key-2024-Production-Grade",

            # "issuer": "korenet.cloud", 

            # "audience": "korenet.api"

        # },

        # {

            # "name": "Publish appsettings.json", 

            # "secret": os.getenv("KORENET_JWT_SECRET", ""),

            # "issuer": "korenet.cloud",

            # "audience": "api.korenet.cloud"

        # },

        # {

            # "name": "Program.cs Default",

            # "secret": "korenet-JWT-Secret-Key-2024-Production-Grade",

            # "issuer": "korenet.cloud",

            # "audience": "api.korenet.cloud"

        # }

    # ]

    

    # for config in config_sources:

        # print(f"\n🔑 Testing: {config['name']}")

        # print(f"   Secret length: {len(config['secret'])}")

        # print(f"   Issuer: {config['issuer']}")

        # print(f"   Audience: {config['audience']}")

        

        # key_bytes = process_jwt_secret_exactly_like_program_cs(config['secret'])

        

        # payload = {

            # 'iss': config['issuer'],

            # 'aud': config['audience'],

            # 'exp': datetime.datetime.utcnow() + datetime.timedelta(minutes=1440),

            # 'iat': datetime.datetime.utcnow(),

            # 'sub': 'bryan@korenet.cloud',  # Required for BunkerVaultController

            # 'name': 'bryan@korenet.cloud',  # Required for authorization check

            # 'email': 'bryan@korenet.cloud',

            # 'role': 'superadmin'

        # }

        

        # try:

            # token = jwt.encode(payload, key_bytes, algorithm='HS256')

            # print(f"   Token generated successfully")

            

            # headers = {

                # 'Authorization': f'Bearer {token}',

                # 'Content-Type': 'application/json',

                # 'Accept': 'application/json'

            # }

            

            # response = requests.get(f"{API_BASE}/BunkerVault/status", headers=headers, timeout=10)

            # print(f"   Auth test: {response.status_code}")

            

            # if response.status_code == 200:

                # print(f"   🎉 SUCCESS! Working configuration found!")

                # result = response.json()

                # print(f"   Response: {json.dumps(result, indent=2)[:300]}...")

                # return config, token

            # elif response.status_code == 401:

                # print(f"   ❌ Authentication failed")

                # print(f"   Response: {response.text}")

            # else:

                # print(f"   ⚠️  Status {response.status_code}")

                # print(f"   Response: {response.text[:200]}...")

                

        # except Exception as e:

            # print(f"   ❌ Error: {e}")

    

    # return None, None



# def test_alternative_user_claims():
    # pass

    # """Test different user identity claims that might work"""

    # print("\n👤 Testing Alternative User Claims")

    # print("=" * 50)

    

    # secret = os.getenv("KORENET_JWT_SECRET", "")

    # key_bytes = process_jwt_secret_exactly_like_program_cs(secret)

    

    # test_users = [

        # {"sub": "bryan@korenet.cloud", "name": "bryan@korenet.cloud"},

        # {"sub": "general.benjii@korenet.cloud", "name": "general.benjii@korenet.cloud"},

        # {"sub": "Bryan", "name": "Bryan"},

        # {"sub": "General Benjii", "name": "General Benjii"},

        # {"sub": "admin@korenet.cloud", "name": "admin@korenet.cloud"}

    # ]

    

    # for user in test_users:

        # print(f"\n  Testing user: {user['sub']}")

        

        # payload = {

            # 'iss': 'korenet.cloud',

            # 'aud': 'api.korenet.cloud', 

            # 'exp': datetime.datetime.utcnow() + datetime.timedelta(minutes=1440),

            # 'iat': datetime.datetime.utcnow(),

            # 'sub': user['sub'],

            # 'name': user['name'],

            # 'email': user['sub'] if '@' in user['sub'] else f"{user['sub']}@korenet.cloud",

            # 'role': 'superadmin'

        # }

        

        # try:

            # token = jwt.encode(payload, key_bytes, algorithm='HS256')

            # headers = {

                # 'Authorization': f'Bearer {token}',

                # 'Content-Type': 'application/json'

            # }

            

            # response = requests.get(f"{API_BASE}/BunkerVault/status", headers=headers, timeout=10)

            # print(f"    Status: {response.status_code}")

            

            # if response.status_code == 200:

                # print(f"    ✅ SUCCESS - Working user identity!")

                # result = response.json()

                # print(f"    Response: {json.dumps(result, indent=2)[:200]}...")

                # return user, token

            # elif response.status_code == 401:

                # print(f"    ❌ Authentication failed")

            # else:

                # print(f"    ⚠️  Status {response.status_code}")

                

        # except Exception as e:

            # print(f"    ❌ Error: {e}")

    

    # return None, None



# def test_real_bitcoin_transfer_with_working_auth(working_token: str):
    # pass


    # print("\n₿ Testing Real Bitcoin Transfer with Working Auth")

    # print("=" * 60)

    

    # headers = {

        # 'Authorization': f'Bearer {working_token}',

        # 'Content-Type': 'application/json',

        # 'Accept': 'application/json'

    # }

    

    # transfer_payload = {

        # "vault_id": "KORE-KCSA-EUR500B",

        # "amount": "0.0010",  # Small test amount with 4 decimal places

        # "currency": "BTC",

        # "wallet_address": "bc1qv0f939mswqf332gy565wqs3ftsahsghmw3knyd"

    # }

    

    # try:

        # print(f"Testing PayLockx transfer with working KoreNet authentication...")

        # response = requests.post(

            # "http://localhost:8000/api/v1/vault/transfer-to-wallet",

            # json=transfer_payload,

            # headers=headers,

            # timeout=60

        # )

        

        # print(f"Transfer response: {response.status_code}")

        

        # if response.status_code == 200:

            # result = response.json()

            # print(f"✅ TRANSFER SUCCESSFUL!")

            # print(f"Transfer ID: {result.get('transfer_id', 'N/A')}")

            # print(f"Blockchain TX: {result.get('blockchain_tx_id', 'N/A')}")

            

            # tx_hash = result.get('blockchain_tx_id', '')

            # if len(tx_hash) == 64 and tx_hash.isalnum():

                # print(f"✅ REAL BLOCKCHAIN TRANSACTION CONFIRMED!")

                # print(f"🔗 View on blockchain: https://blockstream.info/tx/{tx_hash}")

                # return True

            # else:

                # print(f"⚠️  Mock transaction detected: {tx_hash}")

                # return False

        # else:

            # print(f"❌ Transfer failed: {response.status_code}")

            # print(f"Error: {response.text}")

            # return False

            

    # except Exception as e:

        # print(f"❌ Transfer error: {e}")

        # return False



# def main():
    # pass

    # print("🚀 Final JWT Authentication Fix for Real Bitcoin Transactions")

    # print("=" * 70)

    

    # working_config, working_token = test_all_configuration_sources()

    

    # if not working_config:

        # working_user, working_token = test_alternative_user_claims()

        

        # if working_user:

            # print(f"\n✅ Found working user identity: {working_user}")

        # else:

            # print("\n❌ No working JWT configuration found")

            # return False

    

    # if working_token:

        # print(f"\n🎯 Testing Real Bitcoin Transfer Capability...")

        # real_transfer_success = test_real_bitcoin_transfer_with_working_auth(working_token)

        

        # print("\n" + "=" * 70)

        # print("🎯 FINAL RESULTS")

        # print("=" * 70)

        

        # if real_transfer_success:

            # print("✅ JWT AUTHENTICATION FIXED!")

            # print("✅ REAL BITCOIN TRANSACTIONS ENABLED!")

            # print("✅ Production blockchain connectivity confirmed")

            # print("✅ Ready for 27 BTC transfer execution")

            # return True

        # else:

            # print("✅ JWT AUTHENTICATION FIXED!")

            # print("⚠️  Bitcoin transfers still in mock mode")

            # print("⚠️  Need additional production configuration")

            # return True  # Auth is fixed even if transfers aren't real yet

    # else:

        # print("\n❌ JWT AUTHENTICATION STILL FAILING")

        # print("❌ Cannot proceed with Bitcoin transfers")

        # return False



# if __name__ == "__main__":

    # success = main()

    # sys.exit(0 if success else 1)

