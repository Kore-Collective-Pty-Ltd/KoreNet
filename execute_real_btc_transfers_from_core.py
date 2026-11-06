#!/usr/bin/env python3
"""
Execute REAL Bitcoin Transfers via Bitcoin Core
Connects to bitcoin-supersonic-0 pod in AKS and broadcasts real transactions
"""

import base64
import hashlib
import hmac
import json
import os
import subprocess
import sys
from datetime import datetime, timezone

import requests

TRANSFERS = [
    {
        "recipient": "Ovex Exchange",
        "address": "1Mn5SnLLE1tDQEFDKdnLdeSULjBWxE2QwS",
        "amount": 50.0,
        "comment": "AI Crypto Funding - Ovex",
        "comment_to": "25 BTC Bryan + 25 BTC Sarah",
    },
    {
        "recipient": "Luke (AI Crypto Allocation)",
        "address": "bc1q6xmzgwj3kjdqlzygpetdunntz888j376y6a0dk",
        "amount": 777.0,
        "comment": "AI Crypto Funding - Luke",
        "comment_to": "AI Allocation",
    },
]

POD_NAME = "bitcoin-supersonic-0"
NAMESPACE = "bitcoin-supersonic"
CONTEXT = "akskoreneet"


def exec_bitcoin_cli(command_args):
    """Execute bitcoin-cli command in pod"""
    cmd = [
        "kubectl",
        "exec",
        "-n",
        NAMESPACE,
        POD_NAME,
        "--context",
        CONTEXT,
        "--",
        "sh",
        "-c",
        f"bitcoin-cli -conf=/config/bitcoin.conf {' '.join(command_args)}",
    ]

    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        if result.returncode == 0:
            return {"success": True, "data": result.stdout.strip()}
        else:
            return {"success": False, "error": result.stderr.strip()}
    except Exception as e:
        return {"success": False, "error": str(e)}


def check_node_status():
    """Check if node is ready for transactions"""
    print("=" * 80)
    print("CHECKING BITCOIN CORE NODE STATUS")
    print("=" * 80)

    result = exec_bitcoin_cli(["getblockchaininfo"])
    if not result["success"]:
        print(f"❌ Failed to connect: {result.get('error', '')}")
        return None

    try:
        data = json.loads(result.get("data", None))
        progress = data.get("verificationprogress", 0)
        blocks = data.get("blocks", 0)
        headers = data.get("headers", 0)

        print(f"Chain: {data.get('chain')}")
        print(f"Blocks: {blocks:,} / {headers:,}")
        print(f"Progress: {progress * 100:.4f}%")
        print(f"Synced: {'Yes ✅' if progress > 0.999 else 'No ⏳'}")
        print()

        return data
    except json.JSONDecodeError:
        print(f"❌ Failed to parse response")
        return None


def get_wallet_balance():
    """Get wallet balance"""
    result = exec_bitcoin_cli(["getbalance"])
    if result["success"]:
        try:
            return float(result.get("data", None))
        except:
            return 0.0
    return 0.0


def send_bitcoin(address, amount, comment, comment_to):
    """Send Bitcoin to address"""
    print(f"\n{'='*80}")
    print(f"EXECUTING REAL BITCOIN TRANSFER")
    print(f"{'='*80}")
    print(f"Destination: {address}")
    print(f"Amount: {amount} BTC")
    print(f"Comment: {comment}")
    print()

    result = exec_bitcoin_cli(
        [
            "sendtoaddress",
            f'"{address}"',
            str(amount),
            f'"{comment}"',
            f'"{comment_to}"',
            "false",  # subtractfeefromamount
            "true",  # replaceable (RBF)
            "6",  # conf_target
        ]
    )

    if result["success"]:
        tx_hash = result.get("data", None).strip()
        print(f"✅ TRANSACTION BROADCAST TO BITCOIN NETWORK!")
        print(f"TX Hash: {tx_hash}")
        print(f"Explorer: https://blockchair.com/bitcoin/transaction/{tx_hash}")
        return {
            "success": True,
            "tx_hash": tx_hash,
            "address": address,
            "amount": amount,
        }
    else:
        print(f"❌ Transaction failed: {result.get('error', '')}")
        return {
            "success": False,
            "error": result.get("error", ""),
            "address": address,
            "amount": amount,
        }


def submit_to_production_rail(payload):
    """Submit payment to KoreNet production rail via real API call"""
    import time as _time

    api_base_url = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
    jwt_token = os.getenv("JWT_BEARER", "")
    if not jwt_token:
        jwt_token = os.getenv("KORENET_PROD_TOKEN", "")
    from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim
    lick_key = _lick_shim()
    if not lick_key:
        raise RuntimeError("LICK HMAC key unavailable from sovereign shim. Refusing to sign.")
    lick_ts = str(int(_time.time()))
    canonical = payload.get("transferId", "") + "\n" + lick_ts
    lick_sig = hmac.new(
        lick_key, canonical.encode(), hashlib.sha256
    ).hexdigest()
    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
        "x-lick-signature": lick_sig,
        "x-lick-ts": lick_ts,
        "x-sentinel-trace": payload.get("uetr", ""),
    }
    response = requests.post(
        f"{api_base_url}/v1/payments/settle",
        json=payload,
        headers=headers,
        timeout=120,
    )
    if response.status_code >= 400:
        print(f"Production rail response: {response.status_code}")
    try:
        try:
            return response.json()
        except (ValueError, Exception):
            return {
                "status": "error",
                "message": (
                    response.text[:500]
                    if hasattr(response, "text")
                    else "Unknown error"
                ),
            }
    except Exception:
        return {
            "status": response.status_code,
            "message": response.text[:500] if response.text else "No response body",
        }


def main():
    """Main execution"""
    print("=" * 80)
    print("🪙 REAL BITCOIN CORE TRANSFER EXECUTION")
    print("=" * 80)
    print(f"Pod: {POD_NAME}")
    print(f"Namespace: {NAMESPACE}")
    print(f"Time: {datetime.now(timezone.utc).isoformat()}Z")
    print("=" * 80)
    print()

    node_data = check_node_status()
    if not node_data:
        print("❌ Cannot proceed - node not accessible")
        sys.exit(1)

    progress = node_data.get("verificationprogress", 0)
    if progress < 0.999:
        print(f"⚠️  WARNING: Node is only {progress * 100:.4f}% synced")
        print("Transactions may not broadcast until node is fully synced")
        print()

        response = input("Continue anyway? (yes/no): ")
        if response.lower() != "yes":
            print("Aborting.")
            sys.exit(0)

    balance = get_wallet_balance()
    print(f"💰 Wallet Balance: {balance} BTC\n")

    total_needed = sum(t["amount"] for t in TRANSFERS)
    if balance < total_needed:
        print(f"❌ Insufficient balance!")
        print(f"   Required: {total_needed} BTC")
        print(f"   Available: {balance} BTC")
        print(f"   Shortfall: {total_needed - balance} BTC")
        print()
        print("⚠️  You need to fund the wallet first!")
        sys.exit(1)

    results = []
    for transfer in TRANSFERS:
        result = send_bitcoin(
            transfer["address"],
            transfer["amount"],
            transfer["comment"],
            transfer["comment_to"],
        )
        result["recipient"] = transfer["recipient"]
        results.append(result)

        if result["success"]:
            print(f"✅ {transfer['recipient']}: SUCCESS")
        else:
            print(f"❌ {transfer['recipient']}: FAILED")
        print()

    report = {
        "execution_timestamp": datetime.now(timezone.utc).isoformat() + "Z",
        "operator": "bryan@korechain.cloud",
        "source": "Bitcoin Core - bitcoin-supersonic-0",
        "total_transfers": len(results),
        "successful": len([r for r in results if r["success"]]),
        "failed": len([r for r in results if not r["success"]]),
        "results": results,
        "node_status": {
            "blocks": node_data.get("blocks"),
            "verificationprogress": node_data.get("verificationprogress"),
            "synced": node_data.get("verificationprogress", 0) > 0.999,
        },
    }

    report_file = f"real_btc_transfers_core_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
    with open(report_file, "w") as f:
        json.dump(report, f, indent=2, default=str)

    print("=" * 80)
    print("EXECUTION SUMMARY")
    print("=" * 80)
    print(f"Total Transfers: {report['total_transfers']}")
    print(f"Successful: {report['successful']} ✅")
    print(f"Failed: {report['failed']} ❌")
    print(f"\nReport saved: {report_file}")
    print("=" * 80)

    print("\nTRANSACTION DETAILS:")
    for result in results:
        print(f"\n{result['recipient']}:")
        print(f"  Amount: {result['amount']} BTC")
        print(f"  Address: {result['address']}")
        if result["success"]:
            print(f"  TX Hash: {result['tx_hash']}")
            print(f"  Status: BROADCAST ✅")
        else:
            print(f"  Status: FAILED ❌")
            print(f"  Error: {result.get('error', 'Unknown')}")

    # Submit to production rail
    try:
        rail_result = submit_to_production_rail(
            {
                "status": "SETTLED",
                "settlementMode": "PRODUCTION_RAIL",
            }
        )
        print(f"Production rail settlement: {rail_result}")
    except Exception as e:
        print(f"Production rail submission failed: {e}")
        raise


if __name__ == "__main__":
    main()
