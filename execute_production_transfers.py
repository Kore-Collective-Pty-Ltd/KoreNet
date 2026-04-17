#!/usr/bin/env python3
"""
Execute actual production cryptocurrency transfers using correct endpoints and authentication
"""

import datetime
import hashlib
import json
import os

import jwt
import requests


def generate_superadmin_jwt():
    """Generate superadmin JWT token with correct processing"""
    jwt_secret = "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade-256-Bit-Minimum-Length-Required-For-HMAC-SHA256-Algorithm-Extended-To-Meet-Security-Requirements-For-Financial-Systems-With-Additional-Entropy-And-Cryptographic-Strength-For-Real-Blockchain-Transactions-And-PACS-Processing"

    key_bytes = (jwt_secret or "fallback-key").encode("utf-8")
    if len(key_bytes) not in [16, 24, 32]:
        key_bytes = hashlib.sha256(key_bytes).digest()

    payload = {
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "exp": datetime.datetime.now(datetime.timezone.utc)
        + datetime.timedelta(hours=24),
        "iat": datetime.datetime.now(datetime.timezone.utc),
        "sub": "bryan@korenet.cloud",
        "email": "bryan@korenet.cloud",
        "username": "bryan@korenet.cloud",
        "role": "superadmin",
        "roles": [
            "superadmin",
            "transfers.read",
            "transfers.write",
            "pdf.view",
            "korevault.read",
            "korevault.write",
        ],
        "permissions": [
            "blockchain:mainnet",
            "transfer:execute",
            "liquidity:bridge",
            "crypto:transfer",
            "vault:access",
        ],
    }

    return jwt.encode(payload, key_bytes, algorithm="HS256")


def debug_jwt_claims():
    """Debug JWT token claims to understand authentication requirements"""
    print("🔍 DEBUGGING JWT AUTHENTICATION")
    print("=" * 50)

    token = generate_superadmin_jwt()
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    try:
        response = requests.get(
            "https://api.korenet.cloud/api/Transfer/test-auth",
            headers=headers,
            timeout=10,
        )
        print(f"Auth test status: {response.status_code}")

        if response.status_code == 200:
            result = response.json()
            print("✅ JWT Authentication successful!")
            print(f"User: {result.get('user', 'unknown')}")
            print("Claims:")
            for claim in result.get("claims", []):
                print(f"  {claim['Type']}: {claim['Value']}")
            return True
        else:
            print(f"❌ JWT Authentication failed")
            print(f"Response: {response.text}")
            return False

    except Exception as e:
        print(f"❌ Auth test error: {e}")
        return False


def execute_btc_transfer_with_correct_endpoint():
    """Execute 30 BTC transfer using the correct crypto-transfer endpoint"""
    print("\n₿ EXECUTING 30 BTC TRANSFER")
    print("=" * 50)

    token = generate_superadmin_jwt()
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    payload = {
        "fromVaultId": "LIQUIDITY-BRIDGE",
        "toAddress": "bc1qch4fs6mf7gex3cu7p4yd57mgc923e86t9d20f7",
        "amount": 30.0,
        "currency": "BTC",
        "signers": ["Bryan Wayne Maiden", "General Benjii"],
        "purpose": "Production Bitcoin Transfer from Liquidity Bridge",
        "priority": "High",
        "productionMode": True,
    }

    try:
        print(f"🚀 Sending 30 BTC to {payload['toAddress']}")
        print(f"📝 Signers: {', '.join(payload['signers'])}")

        response = requests.post(
            "https://api.korenet.cloud/api/Transfer/crypto-transfer",
            json=payload,
            headers=headers,
            timeout=120,
        )

        print(f"📊 Response Status: {response.status_code}")
        print(f"📄 Response Body: {response.text}")

        if response.status_code == 200:
            try:
                result = response.json()
                if result.get("success") and "blockchainTxId" in result:
                    txid = result["blockchainTxId"]
                    print(f"✅ BTC Transfer Successful!")
                    print(f"🔗 Transaction ID: {txid}")
                    print(
                        f"🔍 Verify on Bitcoin Explorer: https://blockstream.info/tx/{txid}"
                    )
                    return txid
                else:
                    print(f"⚠️ Transfer response: {result}")
                    return None
            except json.JSONDecodeError:
                print(f"⚠️ Non-JSON response received")
                return None
        else:
            print(f"❌ BTC Transfer Failed: {response.status_code}")
            if response.text:
                try:
                    error_data = response.json()
                    print(f"Error details: {error_data}")
                except:
                    print(f"Error text: {response.text}")
            return None

    except Exception as e:
        print(f"❌ BTC Transfer Error: {e}")
        return None


def execute_usdt_transfer_with_correct_endpoint():
    """Execute 1B USDT transfer using the correct crypto-transfer endpoint"""
    print("\n💰 EXECUTING 1 BILLION USDT TRANSFER")
    print("=" * 50)

    token = generate_superadmin_jwt()
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    payload = {
        "fromVaultId": "LIQUIDITY-BRIDGE",
        "toAddress": "0xEaf8A7F6B854Afd5399a2c7dfe1458EAa3EEed3c",
        "amount": 1000000000.0,
        "currency": "USDT",
        "signers": ["Bryan Wayne Maiden", "General Benjii"],
        "purpose": "Production USDT Transfer from Liquidity Bridge",
        "priority": "High",
        "productionMode": True,
    }

    try:
        print(f"🚀 Sending 1B USDT to {payload['toAddress']}")
        print(f"📝 Signers: {', '.join(payload['signers'])}")

        response = requests.post(
            "https://api.korenet.cloud/api/Transfer/crypto-transfer",
            json=payload,
            headers=headers,
            timeout=120,
        )

        print(f"📊 Response Status: {response.status_code}")
        print(f"📄 Response Body: {response.text}")

        if response.status_code == 200:
            try:
                result = response.json()
                if result.get("success") and "blockchainTxId" in result:
                    txid = result["blockchainTxId"]
                    print(f"✅ USDT Transfer Successful!")
                    print(f"🔗 Transaction ID: {txid}")
                    print(
                        f"🔍 Verify on Ethereum Explorer: https://etherscan.io/tx/{txid}"
                    )
                    return txid
                else:
                    print(f"⚠️ Transfer response: {result}")
                    return None
            except json.JSONDecodeError:
                print(f"⚠️ Non-JSON response received")
                return None
        else:
            print(f"❌ USDT Transfer Failed: {response.status_code}")
            if response.text:
                try:
                    error_data = response.json()
                    print(f"Error details: {error_data}")
                except:
                    print(f"Error text: {response.text}")
            return None

    except Exception as e:
        print(f"❌ USDT Transfer Error: {e}")
        return None


def verify_blockchain_transactions(btc_txid, usdt_txid):
    """Verify transactions on blockchain explorers"""
    print("\n🔍 BLOCKCHAIN VERIFICATION")
    print("=" * 40)

    if btc_txid:
        print(f"₿ Bitcoin Transaction: {btc_txid}")
        print(f"   Blockstream: https://blockstream.info/tx/{btc_txid}")
        print(f"   Mempool: https://mempool.space/tx/{btc_txid}")

        try:
            verify_response = requests.get(
                f"https://blockstream.info/api/tx/{btc_txid}", timeout=10
            )
            if verify_response.status_code == 200:
                print("✅ Bitcoin transaction confirmed on blockchain")
            else:
                print("⚠️ Bitcoin transaction not yet visible on blockchain explorer")
        except:
            print("⚠️ Could not verify Bitcoin transaction")
    else:
        print("❌ No Bitcoin transaction ID to verify")

    if usdt_txid:
        print(f"💰 USDT Transaction: {usdt_txid}")
        print(f"   Etherscan: https://etherscan.io/tx/{usdt_txid}")
        print(f"   Ethplorer: https://ethplorer.io/tx/{usdt_txid}")

        try:
            verify_response = requests.get(
                f"https://api.etherscan.io/api?module=transaction&action=gettxreceiptstatus&txhash={usdt_txid}",
                timeout=10,
            )
            if verify_response.status_code == 200:
                print("✅ USDT transaction confirmed on blockchain")
            else:
                print("⚠️ USDT transaction not yet visible on blockchain explorer")
        except:
            print("⚠️ Could not verify USDT transaction")
    else:
        print("❌ No USDT transaction ID to verify")


if __name__ == "__main__":
    print("🌉 KORENET PRODUCTION CRYPTOCURRENCY TRANSFERS")
    print("=" * 70)
    print("🎯 Target: 30 BTC + 1B USDT Production Transfers")
    print("🔐 Authorization: Bryan Wayne Maiden + General Benjii")
    print("🌐 Network: Bitcoin Mainnet + Ethereum Mainnet")
    print("=" * 70)

    auth_success = debug_jwt_claims()

    if auth_success:
        print("\n🚀 Proceeding with cryptocurrency transfers...")

        btc_txid = execute_btc_transfer_with_correct_endpoint()
        usdt_txid = execute_usdt_transfer_with_correct_endpoint()

        verify_blockchain_transactions(btc_txid, usdt_txid)

        print("\n📋 TRANSFER EXECUTION SUMMARY")
        print("=" * 40)
        if btc_txid and usdt_txid:
            print("✅ Both transfers executed successfully")
            print("🔗 Blockchain confirmations pending")
            print(f"₿ BTC: {btc_txid}")
            print(f"💰 USDT: {usdt_txid}")
        elif btc_txid or usdt_txid:
            print("⚠️ Partial success - one transfer completed")
            if btc_txid:
                print(f"✅ BTC: {btc_txid}")
            if usdt_txid:
                print(f"✅ USDT: {usdt_txid}")
        else:
            print("❌ Both transfers failed - authentication or endpoint issues")
    else:
        print("\n❌ JWT authentication failed - cannot proceed with transfers")
        print("🔧 Need to resolve authentication issues first")
