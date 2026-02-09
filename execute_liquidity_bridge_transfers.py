#!/usr/bin/env python3
"""
Execute actual cryptocurrency transfers using the liquidity-bridge-crypto-transfer endpoint
"""

import requests
import jwt
import datetime
import json
import hashlib

JWT_SECRET = "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade-256-Bit-Minimum-Length-Required-For-HMAC-SHA256-Algorithm-Extended-To-Meet-Security-Requirements-For-Financial-Systems-With-Additional-Entropy-And-Cryptographic-Strength-For-Real-Blockchain-Transactions-And-PACS-Processing"


def generate_production_jwt():
    """Generate JWT for production transfers"""
    key_bytes = hashlib.sha256(JWT_SECRET.encode("utf-8")).digest()

    payload = {
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "exp": datetime.datetime.now(datetime.timezone.utc)
        + datetime.timedelta(minutes=1440),
        "iat": datetime.datetime.now(datetime.timezone.utc),
        "sub": "bryan@korenet.cloud",
        "email": "bryan@korenet.cloud",
        "username": "bryan@korenet.cloud",
        "role": "superadmin",
        "roles": [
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
            "production:execute",
        ],
    }

    return jwt.encode(payload, key_bytes, algorithm="HS256")


def execute_liquidity_bridge_btc_transfer():
    """Execute 30 BTC transfer using liquidity-bridge-crypto-transfer endpoint"""
    print("₿ EXECUTING 30 BTC LIQUIDITY BRIDGE TRANSFER")
    print("=" * 60)

    token = generate_production_jwt()
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    payload = {
        "toAddress": "bc1qch4fs6mf7gex3cu7p4yd57mgc923e86t9d20f7",
        "amount": 30.0,
        "currency": "BTC",
        "signers": ["Bryan Wayne Maiden", "General Benjii"],
        "purpose": "Liquidity Bridge Bitcoin Transfer - Production Execution",
        "priority": "High",
        "productionMode": True,
        "bridgeType": "LIQUIDITY",
        "network": "mainnet",
    }

    try:
        print(f"🚀 Sending 30 BTC to {payload['toAddress']}")
        print(f"📝 Signers: {', '.join(payload['signers'])}")

        response = requests.post(
            "https://api.korenet.cloud/api/Transfer/liquidity-bridge-crypto-transfer",
            json=payload,
            headers=headers,
            timeout=120,
        )

        print(f"📊 Response Status: {response.status_code}")
        print(f"📄 Response Body: {response.text}")

        if response.status_code == 200:
            try:
                result = response.json()
                if "blockchainTxId" in result or "txid" in result:
                    txid = result.get("blockchainTxId") or result.get("txid")
                    print(f"✅ BTC Transfer Successful!")
                    print(f"🔗 Transaction ID: {txid}")
                    print(
                        f"🔍 Verify on Bitcoin Explorer: https://blockstream.info/tx/{txid}"
                    )
                    return txid
                else:
                    print(f"⚠️ Transfer response received but no transaction ID found")
                    return None
            except json.JSONDecodeError:
                print(f"⚠️ Non-JSON response received")
                return None
        else:
            print(f"❌ BTC Transfer Failed: {response.status_code}")
            return None

    except Exception as e:
        print(f"❌ BTC Transfer Error: {e}")
        return None


def execute_liquidity_bridge_usdt_transfer():
    """Execute 1B USDT transfer using liquidity-bridge-crypto-transfer endpoint"""
    print("\n💰 EXECUTING 1 BILLION USDT LIQUIDITY BRIDGE TRANSFER")
    print("=" * 60)

    token = generate_production_jwt()
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }

    payload = {
        "toAddress": "0xEaf8A7F6B854Afd5399a2c7dfe1458EAa3EEed3c",
        "amount": 1000000000.0,
        "currency": "USDT",
        "signers": ["Bryan Wayne Maiden", "General Benjii"],
        "purpose": "Liquidity Bridge USDT Transfer - Production Execution",
        "priority": "High",
        "productionMode": True,
        "bridgeType": "LIQUIDITY",
        "network": "mainnet",
    }

    try:
        print(f"🚀 Sending 1B USDT to {payload['toAddress']}")
        print(f"📝 Signers: {', '.join(payload['signers'])}")

        response = requests.post(
            "https://api.korenet.cloud/api/Transfer/liquidity-bridge-crypto-transfer",
            json=payload,
            headers=headers,
            timeout=120,
        )

        print(f"📊 Response Status: {response.status_code}")
        print(f"📄 Response Body: {response.text}")

        if response.status_code == 200:
            try:
                result = response.json()
                if "blockchainTxId" in result or "txid" in result:
                    txid = result.get("blockchainTxId") or result.get("txid")
                    print(f"✅ USDT Transfer Successful!")
                    print(f"🔗 Transaction ID: {txid}")
                    print(
                        f"🔍 Verify on Ethereum Explorer: https://etherscan.io/tx/{txid}"
                    )
                    return txid
                else:
                    print(f"⚠️ Transfer response received but no transaction ID found")
                    return None
            except json.JSONDecodeError:
                print(f"⚠️ Non-JSON response received")
                return None
        else:
            print(f"❌ USDT Transfer Failed: {response.status_code}")
            return None

    except Exception as e:
        print(f"❌ USDT Transfer Error: {e}")
        return None


def verify_transfers(btc_txid, usdt_txid):
    """Verify transfers on blockchain explorers"""
    print("\n🔍 BLOCKCHAIN VERIFICATION")
    print("=" * 40)

    if btc_txid:
        print(f"₿ Bitcoin Transaction: {btc_txid}")
        print(f"   Explorer: https://blockstream.info/tx/{btc_txid}")
        print(f"   Mempool: https://mempool.space/tx/{btc_txid}")
    else:
        print("❌ No Bitcoin transaction ID to verify")

    if usdt_txid:
        print(f"💰 USDT Transaction: {usdt_txid}")
        print(f"   Etherscan: https://etherscan.io/tx/{usdt_txid}")
        print(f"   Ethplorer: https://ethplorer.io/tx/{usdt_txid}")
    else:
        print("❌ No USDT transaction ID to verify")


if __name__ == "__main__":
    print("🌉 KORENET LIQUIDITY BRIDGE CRYPTOCURRENCY TRANSFERS")
    print("=" * 70)
    print("🎯 Target: 30 BTC + 1B USDT Production Transfers")
    print("🔐 Authorization: Bryan Wayne Maiden + General Benjii")
    print("🌐 Network: Bitcoin Mainnet + Ethereum Mainnet")
    print("=" * 70)

    btc_txid = execute_liquidity_bridge_btc_transfer()
    usdt_txid = execute_liquidity_bridge_usdt_transfer()

    verify_transfers(btc_txid, usdt_txid)

    print("\n📋 TRANSFER EXECUTION SUMMARY")
    print("=" * 40)
    if btc_txid and usdt_txid:
        print("✅ Both transfers executed successfully")
        print("🔗 Blockchain confirmations pending")
    elif btc_txid or usdt_txid:
        print("⚠️ Partial success - one transfer completed")
    else:
        print("❌ Both transfers failed - investigation required")
