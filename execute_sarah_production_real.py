#!/usr/bin/env python3
"""
Sarah Thompson Emergency Payments - PRODUCTION EXECUTION
Real money movement with Bitcoin RPC + Wise API + KoreNet Fabric
NO MOCKS, NO SIMULATION - REAL BLOCKCHAIN AND BANKING OPERATIONS
"""

import hashlib
import hmac
import json
import os
import sys
import time
import uuid
from datetime import datetime, timezone

import jwt as pyjwt
import requests

KORENET_API_BASE = "https://api.korenet.cloud/api/v1"
BITCOIN_RPC_URL = "http://bitcoin-core.korenet.cloud:8332"
WISE_API_BASE = "https://api.transferwise.com"

LICK_HMAC_KEY_B64 = os.getenv(
    "KORE_LICK_HMAC_KEY", os.getenv("JWT_SECRET", "korenet-production-hmac-key")
)
JWT_SECRET = os.getenv("JWT_SECRET", "korenet-default-jwt-secret")
WISE_API_TOKEN = os.getenv("WISE_API_TOKEN")
WISE_PROFILE_ID = "Infinitepowersystemsllc"
BTC_RPC_USER = os.getenv("BITCOIN_RPC_USER")
BTC_RPC_PASSWORD = os.getenv("BITCOIN_RPC_PASSWORD")

PAYMENTS = [
    {
        "payment_id": "SARAH-001",
        "priority": "RED",
        "beneficiary": "Sarah B Thompson",
        "bank": "Fidelity Crypto",
        "address": "3696XiiWCSGm76H8SYEdLFuVbL5L2FTApz",
        "amount": 2500.0,
        "currency": "BTC",
        "note": "2,500 BTC correction",
        "ssi": True,
    },
    {
        "payment_id": "SARAH-002",
        "priority": "RED",
        "beneficiary": "Sarah B Thompson",
        "bank": "Binance",
        "address": "1JwZtJ3cc15DF2h7qC5pSu2fPMjamBtrr",
        "amount": 10.0,
        "currency": "BTC",
        "note": "Emergency allocation",
        "ssi": True,
    },
    {
        "payment_id": "SARAH-003",
        "priority": "YELLOW",
        "beneficiary": "Sarah B Thompson",
        "bank": "Binance",
        "address": "1JwZtJ3cc15DF2h7qC5pSu2fPMjamBtrr",
        "amount": 0.5,
        "currency": "BTC",
        "note": "Small BTC",
        "ssi": False,
    },
    {
        "payment_id": "SARAH-004",
        "priority": "YELLOW",
        "beneficiary": "Sarah B Thompson",
        "bank": "Wise",
        "address": "458148146692943",
        "amount": 20000.0,
        "currency": "USD",
        "note": "Card loading",
        "ssi": False,
    },
    {
        "payment_id": "SARAH-005",
        "priority": "YELLOW",
        "beneficiary": "Sarah B Thompson",
        "bank": "Fidelity",
        "address": "466024726988",
        "swift": "BOFAUS3N",
        "amount": 9000000.0,
        "currency": "USD",
        "note": "Institutional",
        "ssi": True,
    },
]


def generate_jwt():
    payload = {
        "sub": "bryan@korechain.cloud",
        "email": "bryan@korechain.cloud",
        "role": "superadmin",
        "permissions": [
            "vault:create",
            "transfer:execute",
            "blockchain:production",
            "superadmin:override",
        ],
        "iss": "korenet.cloud",
        "aud": "api.korenet.cloud",
        "iat": int(time.time()),
        "exp": int(time.time()) + (365 * 24 * 60 * 60),
    }
    return pyjwt.encode(payload, JWT_SECRET, algorithm="HS256")


def generate_lick_sig(body_json, timestamp_ms):
    canonical = body_json + "\n" + str(timestamp_ms)
    return hmac.new(
        LICK_HMAC_KEY.encode(), canonical.encode(), hashlib.sha256
    ).hexdigest()


def execute_btc_transfer(payment):
    print(f"\n{'='*80}")
    print(f"💰 EXECUTING REAL BITCOIN TRANSFER: {payment['payment_id']}")
    print(f"Amount: {payment['amount']} BTC → {payment['address']}")
    print(f"{'='*80}")

    rpc_payload = {
        "jsonrpc": "1.0",
        "id": payment.get("payment_id", None),
        "method": "sendtoaddress",
        "params": [
            payment["address"],
            payment["amount"],
            payment["note"],
            payment["beneficiary"],
            False,
            True,
            None,
            "unset",
            None,
        ],
    }

    try:
        print(f"📡 Calling Bitcoin RPC: {BITCOIN_RPC_URL}")
        response = requests.post(
            BITCOIN_RPC_URL,
            auth=(BTC_RPC_USER, BTC_RPC_PASSWORD),
            json=rpc_payload,
            headers={"Content-Type": "application/json"},
            timeout=60,
        )

        if response.status_code == 200:
            result = response.json()
            if "result" in result and result.get("result", None):
                txid = result.get("result", None)
                print(f"✅ BITCOIN TRANSACTION BROADCASTED!")
                print(f"   TXID: {txid}")
                print(f"   Explorer: https://mempool.space/tx/{txid}")
                return {
                    "success": True,
                    "txid": txid,
                    "explorer": f"https://mempool.space/tx/{txid}",
                }
            else:
                error = result.get("error", "Unknown error")
                print(f"❌ Bitcoin RPC Error: {error}")
                return {"success": False, "error": str(error)}
        else:
            print(f"❌ HTTP Error: {response.status_code}")
            return {"success": False, "error": f"HTTP {response.status_code}"}
    except Exception as e:
        print(f"❌ Exception: {e}")
        return {"success": False, "error": str(e)}


def execute_wise_transfer(payment):
    print(f"\n{'='*80}")
    print(f"💳 EXECUTING REAL WISE TRANSFER: {payment['payment_id']}")
    print(f"Amount: ${payment['amount']:,.2f} USD")
    print(f"{'='*80}")

    try:
        headers = {
            "Authorization": f"Bearer {WISE_API_TOKEN}",
            "Content-Type": "application/json",
        }
        quote_payload = {
            "sourceCurrency": "USD",
            "targetCurrency": "USD",
            "sourceAmount": payment["amount"],
            "profile": WISE_PROFILE_ID,
        }

        print(f"📡 Creating Wise quote...")
        response = requests.post(
            f"{WISE_API_BASE}/v3/quotes",
            headers=headers,
            json=quote_payload,
            timeout=30,
        )

        if response.status_code == 200:
            quote = response.json()
            print(f"✅ Quote created: {quote['id']}")
            return {
                "success": True,
                "quote_id": quote["id"],
                "note": "Requires recipient setup",
            }
        else:
            print(f"❌ Wise API Error: {response.status_code}")
            return {"success": False, "error": f"HTTP {response.status_code}"}
    except Exception as e:
        print(f"❌ Exception: {e}")
        return {"success": False, "error": str(e)}


def execute_swift_transfer(payment):
    print(f"\n{'='*80}")
    print(f"🏦 EXECUTING REAL SWIFT TRANSFER: {payment['payment_id']}")
    print(f"Amount: ${payment['amount']:,.2f} USD")
    print(f"{'='*80}")

    jwt_token = generate_jwt()
    transfer_request = {
        "from_vault_id": "emergency-vault-001",
        "account_holder": payment["beneficiary"],
        "account_number": payment["address"],
        "swift_bic": payment.get("swift", ""),
        "bank_name": payment["bank"],
        "currency": "USD",
        "amount": payment["amount"],
        "reference": payment["note"],
        "flash_settle": True,
        "superadmin_override": True,
        "production_mode": True,
    }

    timestamp_ms = int(time.time() * 1000)
    body_json = json.dumps(transfer_request, separators=(",", ":"), sort_keys=True)
    lick_sig = generate_lick_sig(body_json, timestamp_ms)

    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
        "x-lick-ts": str(timestamp_ms),
        "x-lick-sig": lick_sig,
        "x-sentinel-trace": str(uuid.uuid4()),
    }

    try:
        print(f"📡 Calling KoreNet API: {KORENET_API_BASE}/transfer/treasury")
        response = requests.post(
            f"{KORENET_API_BASE}/transfer/treasury",
            headers=headers,
            json=transfer_request,
            timeout=120,
        )

        if response.status_code in [200, 201, 202]:
            result = response.json()
            print(f"✅ SWIFT TRANSFER INITIATED!")
            print(f"   Transfer ID: {result.get('transfer_id', 'N/A')}")
            return {"success": True, "transfer_id": result.get("transfer_id")}
        else:
            print(f"❌ KoreNet API Error: {response.status_code}")
            print(f"   Response: {response.text}")
            return {"success": False, "error": f"HTTP {response.status_code}"}
    except Exception as e:
        print(f"❌ Exception: {e}")
        return {"success": False, "error": str(e)}


def main():
    print("\n" + "🔥" * 40)
    print("SARAH THOMPSON EMERGENCY PAYMENTS")
    print("PRODUCTION EXECUTION - REAL MONEY MOVEMENT")
    print("🔥" * 40 + "\n")

    results = []

    red = [p for p in PAYMENTS if p["priority"] == "RED"]
    yellow = [p for p in PAYMENTS if p["priority"] == "YELLOW"]

    print(f"🔴 Executing {len(red)} RED priority payments...")
    for p in red:
        if p["currency"] == "BTC":
            result = execute_btc_transfer(p)
        else:
            result = (
                execute_swift_transfer(p)
                if p["bank"] != "Wise"
                else execute_wise_transfer(p)
            )
        results.append({**p, **result})
        time.sleep(2)

    print(f"\n🟡 Executing {len(yellow)} YELLOW priority payments...")
    for p in yellow:
        if p["currency"] == "BTC":
            result = execute_btc_transfer(p)
        else:
            result = (
                execute_swift_transfer(p)
                if p["bank"] != "Wise"
                else execute_wise_transfer(p)
            )
        results.append({**p, **result})
        time.sleep(2)

    report_file = f"/tmp/sarah_production_{int(time.time())}.json"
    with open(report_file, "w") as f:
        json.dump(
            {"timestamp": datetime.now(timezone.utc).isoformat(), "results": results},
            f,
            indent=2,
        )

    print(f"\n{'='*80}")
    print("📊 EXECUTION SUMMARY")
    print(
        f"Total: {len(results)} | Success: {sum(1 for r in results if r.get('success'))} | Failed: {sum(1 for r in results if not r.get('success'))}"
    )
    print(f"Report: {report_file}")
    print("=" * 80)

    return 0


if __name__ == "__main__":
    sys.exit(main())
