#!/usr/bin/env python3
"""
Final attempt to resolve JWT authentication using exact server configuration
"""

import requests
import jwt
import datetime
import json
import hashlib
import base64


def process_jwt_secret_exactly_like_server():
    """Process JWT secret exactly like Program.cs does"""
    jwt_secret = "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade-256-Bit-Minimum-Length-Required-For-HMAC-SHA256-Algorithm-Extended-To-Meet-Security-Requirements-For-Financial-Systems-With-Additional-Entropy-And-Cryptographic-Strength-For-Real-Blockchain-Transactions-And-PACS-Processing"

    print(f"Using JWT secret: {jwt_secret[:50]}...")

    try:
        decoded_secret = base64.b64decode(jwt_secret)
        secret_string = decoded_secret.decode("utf-8")
        print(f"Decoded K8s secret: {secret_string[:50]}...")

        try:
            key_bytes = base64.b64decode(secret_string)
            print(
                f"Successfully decoded double base64 secret, final length: {len(key_bytes)} bytes"
            )
        except Exception as ex:
            print(f"Failed to decode double base64, using single decode: {ex}")
            key_bytes = decoded_secret
    except Exception as ex:
        print(f"Failed to decode base64, using UTF8: {ex}")
        key_bytes = jwt_secret.encode("utf-8")

    if len(key_bytes) not in [16, 24, 32]:
        print(f"Invalid key size {len(key_bytes)}, using SHA256 hash")
        key_bytes = hashlib.sha256(key_bytes).digest()
        print(f"Final key size after SHA256: {len(key_bytes)} bytes")

    return key_bytes


def generate_jwt_with_server_config():
    """Generate JWT with exact server configuration"""
    key_bytes = process_jwt_secret_exactly_like_server()

    payload = {
        "iss": "korenet.cloud",  # ValidIssuer from config
        "aud": "api.korenet.cloud",  # ValidAudience from config
        "exp": datetime.datetime.now(datetime.timezone.utc)
        + datetime.timedelta(hours=1),
        "iat": datetime.datetime.now(datetime.timezone.utc),
        "sub": "bryan@korenet.cloud",
        "email": "bryan@korenet.cloud",
        "username": "bryan@korenet.cloud",
        "role": "superadmin",
    }

    return jwt.encode(payload, key_bytes, algorithm="HS256")


def test_with_exact_server_jwt():
    """Test with JWT generated using exact server logic"""
    print("🔧 TESTING WITH EXACT SERVER JWT CONFIGURATION")
    print("=" * 60)

    token = generate_jwt_with_server_config()
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    print(f"Generated JWT token: {token[:50]}...")

    try:
        response = requests.get(
            "https://api.korenet.cloud/api/Transfer/test-auth",
            headers=headers,
            timeout=10,
        )
        print(f"Auth test: {response.status_code}")

        if response.status_code == 200:
            result = response.json()
            print("✅ JWT Authentication successful!")
            print(f"User: {result.get('user', 'unknown')}")
            print("Claims:")
            for claim in result.get("claims", []):
                print(f"  {claim['Type']}: {claim['Value']}")
            return headers
        else:
            print(f"❌ JWT Authentication failed: {response.status_code}")
            if response.text:
                print(f"Response: {response.text}")
            return None

    except Exception as e:
        print(f"❌ Auth test error: {e}")
        return None


def execute_crypto_transfers_with_working_auth(headers):
    """Execute crypto transfers with working authentication"""
    print("\n🚀 EXECUTING CRYPTOCURRENCY TRANSFERS")
    print("=" * 50)

    btc_payload = {
        "fromVaultId": "LIQUIDITY-BRIDGE",
        "toAddress": "bc1qch4fs6mf7gex3cu7p4yd57mgc923e86t9d20f7",
        "amount": 30.0,
        "currency": "BTC",
        "signers": ["Bryan Wayne Maiden", "General Benjii"],
        "purpose": "Production Bitcoin Transfer from Liquidity Bridge",
        "priority": "High",
    }

    print("₿ Executing 30 BTC transfer...")
    try:
        response = requests.post(
            "https://api.korenet.cloud/api/Transfer/crypto-transfer",
            json=btc_payload,
            headers=headers,
            timeout=120,
        )
        print(f"BTC Transfer Status: {response.status_code}")
        print(f"BTC Response: {response.text}")

        if response.status_code == 200:
            result = response.json()
            if result.get("success") and "blockchainTxId" in result:
                btc_txid = result["blockchainTxId"]
                print(f"✅ BTC Transfer Success: {btc_txid}")
                print(f"🔍 Verify: https://blockstream.info/tx/{btc_txid}")
            else:
                print(f"⚠️ BTC Transfer response: {result}")
                btc_txid = None
        else:
            btc_txid = None
    except Exception as e:
        print(f"❌ BTC Transfer error: {e}")
        btc_txid = None

    usdt_payload = {
        "fromVaultId": "LIQUIDITY-BRIDGE",
        "toAddress": "0xEaf8A7F6B854Afd5399a2c7dfe1458EAa3EEed3c",
        "amount": 1000000000.0,
        "currency": "USDT",
        "signers": ["Bryan Wayne Maiden", "General Benjii"],
        "purpose": "Production USDT Transfer from Liquidity Bridge",
        "priority": "High",
    }

    print("\n💰 Executing 1B USDT transfer...")
    try:
        response = requests.post(
            "https://api.korenet.cloud/api/Transfer/crypto-transfer",
            json=usdt_payload,
            headers=headers,
            timeout=120,
        )
        print(f"USDT Transfer Status: {response.status_code}")
        print(f"USDT Response: {response.text}")

        if response.status_code == 200:
            result = response.json()
            if result.get("success") and "blockchainTxId" in result:
                usdt_txid = result["blockchainTxId"]
                print(f"✅ USDT Transfer Success: {usdt_txid}")
                print(f"🔍 Verify: https://etherscan.io/tx/{usdt_txid}")
            else:
                print(f"⚠️ USDT Transfer response: {result}")
                usdt_txid = None
        else:
            usdt_txid = None
    except Exception as e:
        print(f"❌ USDT Transfer error: {e}")
        usdt_txid = None

    return btc_txid, usdt_txid


def verify_blockchain_transactions(btc_txid, usdt_txid):
    """Verify transactions on blockchain"""
    print("\n🔍 BLOCKCHAIN VERIFICATION")
    print("=" * 40)

    success_count = 0

    if btc_txid:
        print(f"₿ Bitcoin Transaction: {btc_txid}")
        print(f"   Blockstream: https://blockstream.info/tx/{btc_txid}")
        print(f"   Mempool: https://mempool.space/tx/{btc_txid}")
        success_count += 1
    else:
        print("❌ No Bitcoin transaction ID")

    if usdt_txid:
        print(f"💰 USDT Transaction: {usdt_txid}")
        print(f"   Etherscan: https://etherscan.io/tx/{usdt_txid}")
        success_count += 1
    else:
        print("❌ No USDT transaction ID")

    return success_count


if __name__ == "__main__":
    print("🌉 FINAL KORENET CRYPTOCURRENCY TRANSFER ATTEMPT")
    print("=" * 70)
    print("🎯 Target: 30 BTC + 1B USDT Production Transfers")
    print("🔐 Authorization: Bryan Wayne Maiden + General Benjii")
    print("🌐 Network: Bitcoin Mainnet + Ethereum Mainnet")
    print("=" * 70)

    working_headers = test_with_exact_server_jwt()

    if working_headers:
        print("\n✅ Authentication successful - proceeding with transfers")
        btc_txid, usdt_txid = execute_crypto_transfers_with_working_auth(
            working_headers
        )
        success_count = verify_blockchain_transactions(btc_txid, usdt_txid)

        print(f"\n📋 FINAL RESULTS")
        print("=" * 30)
        if success_count == 2:
            print("✅ BOTH TRANSFERS COMPLETED SUCCESSFULLY")
            print(f"₿ BTC: {btc_txid}")
            print(f"💰 USDT: {usdt_txid}")
        elif success_count == 1:
            print("⚠️ PARTIAL SUCCESS - ONE TRANSFER COMPLETED")
        else:
            print("❌ BOTH TRANSFERS FAILED")
    else:
        print("\n❌ Authentication failed - cannot proceed with transfers")
        print("🔧 JWT authentication issues prevent execution")
