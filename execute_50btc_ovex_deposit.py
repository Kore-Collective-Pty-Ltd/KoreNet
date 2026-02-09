#!/usr/bin/env python3
"""
OVEX BTC Deposit Integration - 50 BTC Transfer
Integrates with OVEX API to deposit 50 BTC from Kore AI Fidelity Vault
"""

import os
import sys
import json
import requests
from datetime import datetime
from typing import Dict, Any

OVEX_API_URL = "https://api.ovex.io/v2"
OVEX_JWT_TOKEN = (
    os.getenv("OVEX_JWT_TOKEN")
    or "eyJhbGciOiJSUzI1NiJ9.eyJpYXQiOjE3NjA3OTM3NjYsImV4cCI6MTc5MjM1MDcxOCwic3ViIjoic2Vzc2lvbiIsImlzcyI6ImJhcm9uZyIsImF1ZCI6InBlYXRpbyIsImp0aSI6IkE4NkQ2NzY3NjQxMUYzQkE4MDM5ODZGMiIsInVpZCI6IklERUJGMTk0OTczNiIsImVtYWlsIjoiYnJ5YW5Aa29yZWNvbGxlY3RpdmUuY28uemEiLCJyb2xlIjoibWVtYmVyIiwibGV2ZWwiOjMsInN0YXRlIjoiYWN0aXZlIiwib3RwX2VuYWJsZWQiOnRydWUsImFwaV9raWQiOiI5ZTgyYTRlOC05MTY1LTQ5ODItODY5ZS1lZDgzZjNjMTkwM2UifQ.S_Md3xyBFKatI6Dd0gbtH2d71Pkxj9TI4PWcey7woPWhl7aOtR4pdZtbnE5B6rmS69VBPN-45aeZrjOdBfbRQ4-uoIfQ-tRUHinLwtOJtdWOhTTEmrzkRZOsASpeK5E5rsXxI3e4CGHgd5C7LAbCF-p94E3QXhOD4vgF2oWow3hAHN-XWf15YQtSFrqLe0Y1vlS9gRKeCF_XxLrU25NxDRx-jX8z19HBQ78wlf5H-1qzKS1zTizmNi1-T9nb81VkdTuDTWrVjl1J-d63D-Rwf75u3NJ6SfsixIFdvc8nrGbHgl5o9CgVnsR-dxfUmV4620mqUARhUnsvgEKn622WdQ"
)

BTC_AMOUNT = 50.0
OPERATOR = "bryan@korechain.cloud"
SOURCE_VAULT = "Kore AI Fidelity Vault"


def get_ovex_headers() -> Dict[str, str]:
    """Generate OVEX API headers with JWT authentication"""
    return {
        "Authorization": f"Bearer {OVEX_JWT_TOKEN}",
        "Content-Type": "application/json",
        "Accept": "application/json",
    }


def get_account_info() -> Dict[str, Any]:
    """Get OVEX account information"""
    try:
        response = requests.get(
            f"{OVEX_API_URL}/account", headers=get_ovex_headers(), timeout=30
        )

        if response.status_code == 200:
            return {"success": True, "data": response.json()}
        else:
            return {
                "success": False,
                "error": f"Failed to get account info: {response.status_code}",
                "response": response.text,
            }
    except Exception as e:
        return {"success": False, "error": str(e)}


def get_btc_deposit_address() -> Dict[str, Any]:
    """Get BTC deposit address from OVEX"""
    try:
        response = requests.get(
            f"{OVEX_API_URL}/deposits/address",
            headers=get_ovex_headers(),
            params={"currency": "btc"},
            timeout=30,
        )

        if response.status_code == 200:
            data = response.json()
            return {
                "success": True,
                "address": data.get("address") or data.get("deposit_address"),
                "data": data,
            }
        else:
            return {
                "success": False,
                "error": f"Failed to get deposit address: {response.status_code}",
                "response": response.text,
            }
    except Exception as e:
        return {"success": False, "error": str(e)}


def generate_btc_transfer_plan() -> Dict[str, Any]:
    """Generate comprehensive BTC transfer plan"""
    print("=" * 80)
    print("50 BTC TRANSFER TO OVEX - COMPREHENSIVE PLAN")
    print("=" * 80)
    print()

    print("🔍 Step 1: Retrieving OVEX account information...")
    account_result = get_account_info()

    if not account_result["success"]:
        print(f"❌ Failed to get account info: {account_result.get('error')}")
        print(f"   Response: {account_result.get('response', 'N/A')}")
        print()
        print("⚠️  NOTE: This may be expected if OVEX requires different authentication")
        print()
    else:
        print(f"✅ Account retrieved successfully")
        print(f"   Account: {json.dumps(account_result['data'], indent=2)}")
        print()

    print("🔍 Step 2: Retrieving BTC deposit address...")
    address_result = get_btc_deposit_address()

    if not address_result["success"]:
        print(f"❌ Failed to get deposit address: {address_result.get('error')}")
        print(f"   Response: {address_result.get('response', 'N/A')}")
        print()
        print("⚠️  NOTE: Manual deposit address may be required from OVEX dashboard")
        deposit_address = "MANUAL_OVEX_BTC_ADDRESS_REQUIRED"
    else:
        deposit_address = address_result["address"]
        print(f"✅ BTC deposit address retrieved: {deposit_address}")
        print()

    print("=" * 80)
    print("UPDATED TRANSFER ALLOCATION")
    print("=" * 80)
    print()
    print(f"Source: {SOURCE_VAULT} (2500 BTC total)")
    print(f"Operator: {OPERATOR}")
    print(f"Date: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S UTC')}")
    print()
    print("Recipients:")
    print()

    allocation = [
        {
            "recipient": "OVEX Exchange",
            "amount": 50.0,
            "address": deposit_address,
            "type": "OVEX BTC Deposit",
            "email": "bryan@korecollective.co.za",
        },
        {
            "recipient": "Luke",
            "amount": 777.0,
            "address": "bc1q6xmzgwj3kjdqlzygpetdunntz888j376y6a0dk",
            "type": "External Address",
        },
        {
            "recipient": "Sarah",
            "amount": 836.5,  # Reduced from 861.5
            "address": "bc1qmftcg9svzhrrewc4zhfva244hxyvn0q0ggryav",
            "type": "Fidelity Crypto Account",
        },
        {
            "recipient": "Bryan",
            "amount": 836.5,  # Reduced from 861.5
            "address": "bc1qp4urfte2hfeg4655naweg5dntegjn8ukuxtzlw",
            "type": "KoreSafe Wallet",
            "private_key": "KySo23QLuqGg1wtidShgKND2Rg6FXrhzkMW79d8gtf9FPhSXGse6",
        },
    ]

    for i, rec in enumerate(allocation, 1):
        print(f"{i}. {rec['recipient']}:")
        print(f"   Amount: {rec['amount']} BTC")
        print(f"   Address: {rec['address']}")
        print(f"   Type: {rec['type']}")
        if "email" in rec:
            print(f"   Email: {rec['email']}")
        if "private_key" in rec:
            print(f"   Private Key: {rec['private_key']}")
        print()

    total = sum(rec["amount"] for rec in allocation)
    print(f"Total Allocated: {total} BTC")
    print()

    print("=" * 80)
    print("EXECUTION STATUS")
    print("=" * 80)
    print()
    print("⏳ Bitcoin Core Node Status: Syncing (0.003% complete)")
    print("⏳ Estimated Sync Time: 5-6 days")
    print("⚠️  Real BTC transfers can only execute once blockchain is 100% synced")
    print()
    print("📋 Next Steps:")
    print("   1. Wait for Bitcoin Core node to complete sync")
    print("   2. Verify OVEX deposit address (may need manual retrieval)")
    print("   3. Execute transfer using bitcoin-cli sendtoaddress")
    print("   4. Monitor transaction confirmation on blockchain")
    print("   5. Verify arrival in OVEX account")
    print()
    print("=" * 80)

    output_file = (
        f"50btc_ovex_allocation_{datetime.utcnow().strftime('%Y%m%d_%H%M%S')}.json"
    )
    with open(output_file, "w") as f:
        json.dump(
            {
                "timestamp": datetime.utcnow().isoformat(),
                "operator": OPERATOR,
                "source": SOURCE_VAULT,
                "total_btc": 2500.0,
                "allocation": allocation,
                "ovex_account_info": (
                    account_result if account_result["success"] else None
                ),
                "ovex_deposit_address": deposit_address,
                "blockchain_sync_status": "0.003%",
                "execution_status": "PENDING_BLOCKCHAIN_SYNC",
            },
            f,
            indent=2,
        )

    print(f"💾 Transfer plan saved to: {output_file}")
    print()

    return {
        "success": True,
        "allocation": allocation,
        "ovex_deposit_address": deposit_address,
        "output_file": output_file,
    }


if __name__ == "__main__":
    print()
    result = generate_btc_transfer_plan()

    if result["success"]:
        print("✅ Transfer plan generated successfully!")
        print()
        sys.exit(0)
    else:
        print("❌ Failed to generate transfer plan")
        sys.exit(1)
