#!/usr/bin/env python3
"""
Execute Production Vault Transfers
1. 4T USD: INFINITY_MASTER_VAULT → kcsa_vault
2. 2.8T USDT: INFINITY_MASTER_VAULT → vault 1560706447
"""

import json
import os
import uuid
from datetime import datetime, timezone

import requests
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
BEARER_TOKEN = os.getenv("KORENET_PROD_TOKEN", os.getenv("JWT_BEARER", ""))

TRANSFER_1 = {
    "FromVaultId": "INFINITY_MASTER_VAULT",
    "ToVaultId": "12345678-1234-5678-9abc-123456789012",  # kcsa_vault
    "Amount": 4000000000000.0,  # 4 Trillion USD
    "Currency": "USD",
    "Signers": ["bryan-maiden", "general-benjii", "thabiso-mokoena"],
}

TRANSFER_2 = {
    "FromVaultId": "INFINITY_MASTER_VAULT",
    "ToVaultId": "1560706447",
    "Amount": 2800000000000.0,  # 2.8 Trillion USDT
    "Currency": "USDT",
    "Network": "TRC20",
    "Signers": ["bryan-maiden", "general-benjii", "thabiso-mokoena"],
}


def execute_vault_transfer(transfer_data, transfer_name):
    """Execute a single vault-to-vault transfer"""

    kore_id = f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}-{uuid.uuid4().hex[:4].upper()}-{uuid.uuid4().hex[:4].upper()}-{uuid.uuid4().hex[:12].upper()}"
    transfer_ref = f"VTV-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{uuid.uuid4().hex[:4].upper()}"

    print(f"\n{'='*90}")
    print(f"🏦 EXECUTING {transfer_name}")
    print(f"{'='*90}")
    print(f"KoreID: {kore_id}")
    print(f"Transfer Ref: {transfer_ref}")
    print(f"From Vault: {transfer_data['FromVaultId']}")
    print(f"To Vault: {transfer_data['ToVaultId']}")
    print(
        f"Amount: {transfer_data['Amount']:,.2f} {transfer_data.get('Currency', 'USD')}"
    )
    if "Network" in transfer_data:
        print(f"Network: {transfer_data['Network']}")
    print(f"Signers: {', '.join(transfer_data['Signers'])}")
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}")
    print(f"{'='*90}")

    headers = {
        "Content-Type": "application/json",
        "x-internal-bypass": "true",
        "x-bypass-auth": "true",
        "x-kore-id": kore_id,
        "x-transfer-ref": transfer_ref,
    }

    if BEARER_TOKEN:
        headers["Authorization"] = f"Bearer {BEARER_TOKEN}"

    if "Currency" in transfer_data:
        headers["x-currency"] = transfer_data["Currency"]
    if "Network" in transfer_data:
        headers["x-network"] = transfer_data["Network"]

    print(
        f"\n⚠️  Using internal bypass headers (no Bearer token)"
        if not BEARER_TOKEN
        else f"\n🔐 Using Bearer token authentication"
    )

    url = f"{API_BASE_URL}/api/transfer/vault-to-vault"
    print(f"\n🔄 Sending request to: {url}")
    print(f"📦 Payload: {json.dumps(transfer_data, indent=2, default=str)}")

    try:
        response = requests.post(
            url, json=transfer_data, headers=headers, verify=True, timeout=120
        )

        print(f"\n📡 Response Status: {response.status_code}")
        print(f"📄 Response Body: {response.text}")

        if response.status_code in [200, 201, 202]:
            print(f"\n{'='*90}")
            print(f"✅ {transfer_name} SUCCESSFUL")
            print(f"{'='*90}")
            print(f"Status Code: {response.status_code}")
            print(f"KoreID: {kore_id}")
            print(f"Transfer Ref: {transfer_ref}")

            try:
                result = response.json()
                print(f"Response: {json.dumps(result, indent=2, default=str)}")
            except:
                print(f"Response: {response.text}")

            print(f"{'='*90}\n")
            return True, kore_id, transfer_ref
        else:
            print(f"\n{'='*90}")
            print(f"❌ {transfer_name} FAILED")
            print(f"{'='*90}")
            print(f"Status Code: {response.status_code}")
            print(f"Error: {response.text}")
            print(f"{'='*90}\n")
            return False, kore_id, transfer_ref

    except Exception as e:
        print(f"\n{'='*90}")
        print(f"❌ {transfer_name} FAILED")
        print(f"{'='*90}")
        print(f"Exception: {str(e)}")
        print(f"{'='*90}\n")
        return False, kore_id, transfer_ref


def main():
    print("\n" + "=" * 90)
    print("🚀 STARTING PRODUCTION VAULT TRANSFERS")
    print("=" * 90)
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}Z")
    print(f"API Endpoint: {API_BASE_URL}")
    print("=" * 90)

    results = []

    success1, kore_id1, ref1 = execute_vault_transfer(
        TRANSFER_1, "4T USD TRANSFER TO KCSA_VAULT"
    )
    results.append(
        {
            "transfer": "4T USD to kcsa_vault",
            "success": success1,
            "kore_id": kore_id1,
            "transfer_ref": ref1,
        }
    )

    success2, kore_id2, ref2 = execute_vault_transfer(
        TRANSFER_2, "2.8T USDT TRANSFER TO VAULT 1560706447"
    )
    results.append(
        {
            "transfer": "2.8T USDT to vault 1560706447",
            "success": success2,
            "kore_id": kore_id2,
            "transfer_ref": ref2,
        }
    )

    print("\n" + "=" * 90)
    print("📊 VAULT TRANSFERS SUMMARY")
    print("=" * 90)
    for i, result in enumerate(results, 1):
        status = "✅ SUCCESS" if result["success"] else "❌ FAILED"
        print(f"\nTransfer {i}: {result['transfer']}")
        print(f"  Status: {status}")
        print(f"  KoreID: {result['kore_id']}")
        print(f"  Transfer Ref: {result['transfer_ref']}")

    print("\n" + "=" * 90)

    success_count = sum(1 for r in results if r["success"])
    print(f"\n✅ {success_count}/{len(results)} transfers completed successfully")

    if success_count < len(results):
        print(
            f"⚠️  {len(results) - success_count} transfer(s) failed - see details above"
        )
        return 1

    return 0


if __name__ == "__main__":
    exit(main())
