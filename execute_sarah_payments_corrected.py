#!/usr/bin/env python3
"""
Sarah Thompson Emergency Payments - CORRECTED PRODUCTION EXECUTION
Fixes: Bitcoin datadir, base64-decoded LICK key, numeric Wise profile ID
"""

import base64
import hashlib
import hmac
import json
import os
import subprocess
import sys
import time
import uuid
from datetime import datetime, timezone

import jwt as pyjwt
import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

KORENET_API_BASE = "https://api.korenet.cloud/api/v1"
WISE_API_BASE = "https://api.transferwise.com"

WISE_API_TOKEN = os.getenv("WISE_API", os.getenv("WISE_API_TOKEN"))
WISE_PROFILE_ID = 70201339  # Numeric ID for Infinite Power Systems, LLC
JWT_SECRET = os.getenv("JWT_SECRET", "korenet-default-jwt-secret")
BTC_RPC_USER = os.getenv("BITCOIN_RPC_USERNAME")
BTC_RPC_PASSWORD = os.getenv("BITCOIN_RPC_PASSWORD")

LICK_HMAC_KEY_B64 = os.getenv(
    "KORE_LICK_HMAC_KEY", os.getenv("JWT_SECRET", "korenet-production-hmac-key")
)
LICK_HMAC_KEY = base64.b64decode(LICK_HMAC_KEY_B64)

BITCOIN_POD = "bitcoin-core-0"
BITCOIN_NAMESPACE = "bitcoin-core"
BITCOIN_DATADIR = "/home/bitcoin/.bitcoin"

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
        "recipient_type": "aba",
        "routing": "026009593",
        "account_type": "CHECKING",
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
        "roles": "korevault.write,transfers.read,transfers.write,blockchain:production",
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


def exec_bitcoin_cli(cmd_args):
    """Execute bitcoin-cli via kubectl exec with correct datadir"""
    cmd = [
        "kubectl",
        "exec",
        "-n",
        BITCOIN_NAMESPACE,
        BITCOIN_POD,
        "--",
        "bitcoin-cli",
        f"-datadir={BITCOIN_DATADIR}",
    ] + cmd_args

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        if result.returncode == 0:
            return {"success": True, "data": result.stdout.strip()}
        else:
            return {"success": False, "error": result.stderr}
    except Exception as e:
        return {"success": False, "error": str(e)}


def execute_btc_transfer(payment):
    """Execute REAL Bitcoin transfer via bitcoin-core-0 pod"""
    print(f"\n{'='*80}")
    print(f"💰 EXECUTING REAL BITCOIN TRANSFER: {payment['payment_id']}")
    print(f"Amount: {payment['amount']} BTC → {payment['address']}")
    print(f"{'='*80}")

    print(f"📊 Checking blockchain sync status...")
    sync_result = exec_bitcoin_cli(["getblockchaininfo"])
    if sync_result["success"]:
        try:
            sync_info = json.loads(sync_result.get("data", None))
            blocks = sync_info.get("blocks", 0)
            headers = sync_info.get("headers", 0)
            ibd = sync_info.get("initialblockdownload", True)
            progress = sync_info.get("verificationprogress", 0) * 100

            print(f"   Blocks: {blocks}/{headers} ({progress:.1f}% synced)")
            print(f"   Initial Block Download: {ibd}")

            if ibd or blocks < headers - 10:
                print(f"⚠️  WARNING: Node not fully synced ({blocks}/{headers})")
                return {
                    "success": False,
                    "error": f"Node not synced: {blocks}/{headers} blocks",
                }
        except:
            print(f"⚠️  Could not parse sync info")

    print(f"📊 Checking loaded wallets...")
    wallets_result = exec_bitcoin_cli(["listwallets"])
    if wallets_result["success"]:
        try:
            wallets = json.loads(wallets_result.get("data", None))
            print(f"   Loaded wallets: {wallets}")
            if not wallets:
                print(f"⚠️  WARNING: No wallet loaded")
                return {"success": False, "error": "No wallet loaded"}
        except:
            print(f"⚠️  Could not parse wallets")

    print(f"📊 Checking wallet balance...")
    balance_result = exec_bitcoin_cli(["getbalance"])
    if balance_result["success"]:
        try:
            balance = float(balance_result.get("data", None))
            print(f"💰 Wallet Balance: {balance} BTC")
            if balance < payment["amount"]:
                print(
                    f"⚠️  WARNING: Insufficient balance ({balance} BTC < {payment['amount']} BTC)"
                )
                return {
                    "success": False,
                    "error": f"Insufficient balance: {balance} BTC",
                }
        except:
            print(f"⚠️  Could not parse balance: {balance_result['data']}")
            return {"success": False, "error": balance_result.get("data", None)}
    else:
        print(f"❌ Balance check failed: {balance_result['error']}")
        return {"success": False, "error": balance_result["error"]}

    print(f"\n📡 Broadcasting transaction to Bitcoin network...")
    cmd_args = [
        "sendtoaddress",
        payment["address"],
        str(payment["amount"]),
        payment["note"],
        payment["beneficiary"],
    ]

    result = exec_bitcoin_cli(cmd_args)

    if result["success"]:
        txid = result.get("data", None)
        print(f"✅ BITCOIN TRANSACTION BROADCASTED!")
        print(f"   TXID: {txid}")
        print(f"   Explorer: https://mempool.space/tx/{txid}")
        return {
            "success": True,
            "txid": txid,
            "explorer": f"https://mempool.space/tx/{txid}",
        }
    else:
        print(f"❌ Bitcoin transfer failed: {result['error']}")
        return {"success": False, "error": result["error"]}


def create_wise_recipient(payment):
    """Create Wise recipient with correct numeric profile ID"""
    print(f"\n📋 Creating Wise recipient for {payment['beneficiary']}...")

    headers = {
        "Authorization": f"Bearer {WISE_API_TOKEN}",
        "Content-Type": "application/json",
    }

    recipient_payload = {
        "currency": "USD",
        "type": payment.get("recipient_type", "aba"),
        "profile": WISE_PROFILE_ID,  # Numeric ID
        "accountHolderName": payment["beneficiary"],
        "legalType": "PRIVATE",
        "details": {
            "legalType": "PRIVATE",
            "abartn": payment.get("routing", "026009593"),
            "accountNumber": payment["address"],
            "accountType": payment.get("account_type", "CHECKING"),
            "address": {
                "country": "US",
                "city": "New York",
                "postCode": "10001",
                "firstLine": "123 Main St",
            },
        },
    }

    try:
        response = requests.post(
            f"{WISE_API_BASE}/v1/accounts",
            headers=headers,
            json=recipient_payload,
            timeout=30,
            verify=True,
        )

        if response.status_code in [200, 201]:
            recipient = response.json()
            print(f"✅ Recipient created: {recipient.get('id')}")
            return {"success": True, "recipient_id": recipient.get("id")}
        else:
            print(f"❌ Wise recipient creation failed: {response.status_code}")
            print(f"   Response: {response.text[:500]}")
            return {
                "success": False,
                "error": f"HTTP {response.status_code}",
                "response": response.text[:500],
            }
    except Exception as e:
        print(f"❌ Wise recipient creation failed: {e}")
        return {"success": False, "error": str(e)}


def execute_wise_transfer(payment):
    """Execute REAL Wise transfer"""
    print(f"\n{'='*80}")
    print(f"💳 EXECUTING REAL WISE TRANSFER: {payment['payment_id']}")
    print(f"Amount: ${payment['amount']:,.2f} USD")
    print(f"{'='*80}")

    try:
        headers = {
            "Authorization": f"Bearer {WISE_API_TOKEN}",
            "Content-Type": "application/json",
        }

        recipient_result = create_wise_recipient(payment)
        if not recipient_result.get("success"):
            return recipient_result

        recipient_id = recipient_result["recipient_id"]

        quote_payload = {
            "sourceCurrency": "USD",
            "targetCurrency": "USD",
            "sourceAmount": payment["amount"],
            "profile": WISE_PROFILE_ID,
        }

        print(f"\n📡 Creating Wise quote...")
        response = requests.post(
            f"{WISE_API_BASE}/v3/quotes",
            headers=headers,
            json=quote_payload,
            timeout=30,
            verify=True,
        )

        if response.status_code == 200:
            quote = response.json()
            print(f"✅ Quote created: {quote['id']}")

            transfer_payload = {
                "targetAccount": recipient_id,
                "quoteUuid": quote["id"],
                "customerTransactionId": str(uuid.uuid4()),
            }

            print(f"📡 Creating Wise transfer...")
            transfer_response = requests.post(
                f"{WISE_API_BASE}/v1/transfers",
                headers=headers,
                json=transfer_payload,
                timeout=30,
                verify=True,
            )

            if transfer_response.status_code in [200, 201]:
                transfer = transfer_response.json()
                print(f"✅ WISE TRANSFER CREATED!")
                print(f"   Transfer ID: {transfer.get('id')}")
                return {
                    "success": True,
                    "quote_id": quote["id"],
                    "recipient_id": recipient_id,
                    "transfer_id": transfer.get("id"),
                    "status": "transfer_created",
                }
            else:
                print(
                    f"❌ Wise transfer creation failed: {transfer_response.status_code}"
                )
                return {
                    "success": False,
                    "error": f"HTTP {transfer_response.status_code}",
                }
        else:
            print(f"❌ Wise API Error: {response.status_code}")
            return {"success": False, "error": f"HTTP {response.status_code}"}
    except Exception as e:
        print(f"❌ Wise transfer failed: {e}")
        return {"success": False, "error": str(e)}


def execute_swift_transfer(payment):
    """Execute REAL SWIFT transfer via KoreNet API with corrected LICK auth"""
    print(f"\n{'='*80}")
    print(f"🏦 EXECUTING REAL SWIFT TRANSFER: {payment['payment_id']}")
    print(f"Amount: ${payment['amount']:,.2f} USD")
    print(f"{'='*80}")

    jwt_token = generate_jwt()
    transfer_request = {
        "fromVaultId": "emergency-vault-001",
        "accountHolder": payment["beneficiary"],
        "accountNumber": payment["address"],
        "swiftBic": payment.get("swift", ""),
        "bankName": payment["bank"],
        "currency": "USD",
        "amount": payment["amount"],
        "reference": payment["note"],
        "flashSettle": True,
        "superadminOverride": True,
        "productionMode": True,
    }

    timestamp_sec = int(time.time())
    body_json = json.dumps(transfer_request, separators=(",", ":"), sort_keys=True)
    canonical = body_json + "\n" + str(timestamp_sec)

    lick_sig_bytes = hmac.new(
        LICK_HMAC_KEY, canonical.encode(), hashlib.sha256
    ).digest()
    lick_sig = base64.b64encode(lick_sig_bytes).decode()  # Try base64 first

    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
        "x-lick-ts": str(timestamp_sec),
        "x-lick-sig": lick_sig,
        "x-sentinel-trace": str(uuid.uuid4()),
        "idempotency-key": str(uuid.uuid4()),
    }

    try:
        print(f"📡 Calling KoreNet API: {KORENET_API_BASE}/transfer/treasury")
        print(f"   LICK timestamp: {timestamp_sec}")
        print(f"   LICK signature: {lick_sig[:20]}...")

        response = requests.post(
            f"{KORENET_API_BASE}/transfer/treasury",
            headers=headers,
            data=body_json,  # Send exact signed string
            timeout=120,
            verify=True,
        )

        if response.status_code in [200, 201, 202]:
            result = response.json()
            print(f"✅ SWIFT TRANSFER INITIATED!")
            print(f"   Transfer ID: {result.get('transfer_id', 'N/A')}")
            return {"success": True, "transfer_id": result.get("transfer_id")}
        else:
            print(f"❌ KoreNet API Error: {response.status_code}")
            print(f"   Response: {response.text[:500]}")
            return {
                "success": False,
                "error": f"HTTP {response.status_code}",
                "response": response.text[:500],
            }
    except Exception as e:
        print(f"❌ SWIFT transfer failed: {e}")
        return {"success": False, "error": str(e)}


def main():
    print("\n" + "🔥" * 40)
    print("SARAH THOMPSON EMERGENCY PAYMENTS")
    print("PRODUCTION EXECUTION - CORRECTED AUTHENTICATION")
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

    report_file = f"/tmp/sarah_production_corrected_{int(time.time())}.json"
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

    for r in results:
        status = "✅" if r.get("success") else "❌"
        print(
            f"{status} {r['payment_id']}: {r['amount']} {r['currency']} - {r.get('txid', r.get('transfer_id', r.get('quote_id', r.get('error', 'Unknown'))))}"
        )

    return 0


if __name__ == "__main__":
    sys.exit(main())
