#!/usr/bin/env python3
"""
Production 50 BTC Transfer from Sohar Bank BTC Reserve to Paired Wallet
Transfers 50 BTC from SOHAR-BANK-BTC-RESERVE to bc1q6d32l7349hmznmz9kvw7nfr9js4uzwlfacpmne
Includes T+0 settlement, complete release workflow, and comprehensive documentation
"""

import hashlib
import json
import os
import sys
import time
import uuid
from datetime import datetime, timezone

import requests

API_BASE_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud")
FROM_VAULT_ID = "SOHAR-BANK-BTC-RESERVE"
TO_ADDRESS = "bc1q6d32l7349hmznmz9kvw7nfr9js4uzwlfacpmne"
AMOUNT_BTC = 50.0
KORE_ID = f"KORE-SOHAR-50BTC-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}"


def get_bearer_token():
    """Get production bearer token from environment"""
    token = os.getenv("KORENET_PROD_TOKEN", os.getenv("JWT_BEARER", ""))
    if not token:
        print("ERROR: KORENET_PROD_TOKEN environment variable not set")
        sys.exit(1)
    return token


def make_api_request(method, endpoint, data=None, description="API request"):
    """Make authenticated API request to KoreNet"""
    token = get_bearer_token()
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json",
        "X-KoreNet-Client": "sohar-50btc-transfer/v1.0",
        "X-KoreNet-Operation": "production-btc-transfer",
    }

    url = f"{API_BASE_URL}{endpoint}"

    print(f"\n{'='*80}")
    print(f"Making {method} request: {description}")
    print(f"URL: {url}")
    if data:
        print(f"Payload: {json.dumps(data, indent=2, default=str)}")
    print(f"{'='*80}\n")

    try:
        if method == "GET":
            response = requests.get(url, headers=headers, timeout=60)
        elif method == "POST":
            response = requests.post(url, headers=headers, json=data, timeout=60)
        elif method == "PUT":
            response = requests.put(url, headers=headers, json=data, timeout=60)
        else:
            raise ValueError(f"Unsupported method: {method}")

        print(f"Response Status: {response.status_code}")

        try:
            response_data = response.json()
            print(f"Response: {json.dumps(response_data, indent=2, default=str)}")
        except:
            print(f"Response Text: {response.text}")
            response_data = {"raw_response": response.text}

        if response.status_code >= 400:
            print(f"WARNING: Request failed with status {response.status_code}")
            return {
                "success": False,
                "error": f"HTTP {response.status_code}",
                "details": response_data,
            }

        return response_data

    except requests.exceptions.RequestException as e:
        print(f"ERROR: Request failed - {str(e)}")
        return {"success": False, "error": str(e)}


def execute_btc_transfer_with_release():
    """Execute 50 BTC transfer with T+0 settlement and release workflow"""
    print("\n" + "=" * 80)
    print("STEP 1: Executing 50 BTC Transfer with T+0 Settlement")
    print("=" * 80)

    payload = {
        "toAddress": TO_ADDRESS,
        "amountBTC": AMOUNT_BTC,
        "fromVaultId": FROM_VAULT_ID,
        "koreId": KORE_ID,
        "priority": "high",  # 200 sat/vB for T+0
        "autoApprove": True,  # Internal operation auto approval
        "signers": ["bryan-maiden"],
    }

    result = make_api_request(
        "POST",
        "/api/bitcoin-wallet/transfer/t0-release",
        payload,
        "Execute 50 BTC transfer with T+0 settlement and release workflow",
    )

    return result


def release_vault_funds():
    """Release funds from Sohar Bank BTC vault"""
    print("\n" + "=" * 80)
    print("STEP 2: Releasing Funds from Sohar Bank BTC Vault")
    print("=" * 80)

    payload = {
        "vaultId": FROM_VAULT_ID,
        "amount": AMOUNT_BTC,
        "currency": "BTC",
        "releaseType": "full",
        "autoApprove": True,
    }

    result = make_api_request(
        "POST",
        "/api/vault/release-funds",
        payload,
        "Release 50 BTC from Sohar Bank vault",
    )

    return result


def dissolve_vault_pairing():
    """Dissolve vault pairing temporarily for release"""
    print("\n" + "=" * 80)
    print("STEP 3: Dissolving Vault Pairing")
    print("=" * 80)

    payload = {
        "vaultId": FROM_VAULT_ID,
        "preserveEscrow": True,  # Preserve escrow accounts
    }

    result = make_api_request(
        "POST",
        "/api/vault/dissolve-pairing",
        payload,
        "Dissolve Sohar Bank vault pairing",
    )

    return result


def sync_with_master_vault():
    """Sync with master vault"""
    print("\n" + "=" * 80)
    print("STEP 4: Syncing with Master Vault")
    print("=" * 80)

    payload = {
        "vaultId": FROM_VAULT_ID,
        "syncType": "full",
    }

    result = make_api_request(
        "POST",
        "/api/vault/sync-master",
        payload,
        "Sync Sohar Bank vault with master vault",
    )

    return result


def broadcast_to_ull():
    """Broadcast transaction to Universal Ledger Layer"""
    print("\n" + "=" * 80)
    print("STEP 5: Broadcasting to Universal Ledger Layer (ULL)")
    print("=" * 80)

    payload = {
        "vaultId": FROM_VAULT_ID,
        "transactionId": KORE_ID,
        "amount": AMOUNT_BTC,
        "currency": "BTC",
        "status": "completed",
        "broadcastTargets": ["ULL", "BALKC", "master_vault", "all_vaults"],
    }

    result = make_api_request(
        "POST",
        "/api/vault/broadcast-ull",
        payload,
        "Broadcast 50 BTC transfer to ULL",
    )

    return result


def reinstate_vault_pairing():
    """Reinstate vault pairing after release"""
    print("\n" + "=" * 80)
    print("STEP 6: Reinstating Vault Pairing")
    print("=" * 80)

    payload = {
        "vaultId": FROM_VAULT_ID,
        "fullRestore": True,
    }

    result = make_api_request(
        "POST",
        "/api/vault/reinstate-pairing",
        payload,
        "Reinstate Sohar Bank vault pairing",
    )

    return result


def execute_kip_resync():
    """Execute KIP resync workflow"""
    print("\n" + "=" * 80)
    print("STEP 7: Executing KIP Resync Workflow")
    print("=" * 80)

    payload = {
        "transactionId": KORE_ID,
        "vaultId": FROM_VAULT_ID,
        "amount": AMOUNT_BTC,
        "currency": "BTC",
        "resyncType": "comprehensive",
    }

    result = make_api_request(
        "POST",
        "/api/kip/resync",
        payload,
        "Execute KIP resync for 50 BTC transfer",
    )

    return result


def save_results(results):
    """Save execution results to JSON file"""
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    filename = f"sohar_50btc_transfer_production_{timestamp}.json"

    output = {
        "execution_timestamp": datetime.now(timezone.utc).isoformat() + "Z",
        "from_vault_id": FROM_VAULT_ID,
        "to_address": TO_ADDRESS,
        "amount_btc": AMOUNT_BTC,
        "kore_id": KORE_ID,
        "results": results,
    }

    with open(filename, "w") as f:
        json.dump(output, f, indent=2, default=str)

    print(f"\n{'='*80}")
    print(f"Results saved to: {filename}")
    print(f"{'='*80}\n")

    return filename


def main():
    """Main execution flow"""
    print("\n" + "=" * 80)
    print("Production 50 BTC Transfer from Sohar Bank BTC Reserve")
    print("=" * 80)
    print(f"From Vault: {FROM_VAULT_ID}")
    print(f"To Address: {TO_ADDRESS}")
    print(f"Amount: {AMOUNT_BTC} BTC")
    print(f"Kore ID: {KORE_ID}")
    print(f"API Base URL: {API_BASE_URL}")
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}Z")
    print("=" * 80)

    results = {}

    # Step 1: Execute BTC transfer with T+0 settlement
    transfer_result = execute_btc_transfer_with_release()
    results["btc_transfer"] = transfer_result
    time.sleep(3)

    # Step 2: Release vault funds
    release_result = release_vault_funds()
    results["fund_release"] = release_result
    time.sleep(2)

    # Step 3: Dissolve vault pairing
    dissolve_result = dissolve_vault_pairing()
    results["pairing_dissolution"] = dissolve_result
    time.sleep(2)

    # Step 4: Sync with master vault
    sync_result = sync_with_master_vault()
    results["master_vault_sync"] = sync_result
    time.sleep(2)

    # Step 5: Broadcast to ULL
    broadcast_result = broadcast_to_ull()
    results["ull_broadcast"] = broadcast_result
    time.sleep(2)

    # Step 6: Reinstate vault pairing
    reinstate_result = reinstate_vault_pairing()
    results["pairing_reinstatement"] = reinstate_result
    time.sleep(2)

    # Step 7: Execute KIP resync
    kip_result = execute_kip_resync()
    results["kip_resync"] = kip_result

    output_file = save_results(results)

    print("\n" + "=" * 80)
    print("EXECUTION SUMMARY")
    print("=" * 80)
    print(f"From Vault: {FROM_VAULT_ID}")
    print(f"To Address: {TO_ADDRESS}")
    print(f"Amount: {AMOUNT_BTC} BTC")
    print(f"Kore ID: {KORE_ID}")
    print(
        f"BTC Transfer: {'✅ Success' if transfer_result.get('success', False) else '❌ Failed'}"
    )
    print(
        f"Fund Release: {'✅ Success' if release_result.get('success', False) else '❌ Failed'}"
    )
    print(
        f"Pairing Dissolution: {'✅ Success' if dissolve_result.get('success', False) else '❌ Failed'}"
    )
    print(
        f"Master Vault Sync: {'✅ Success' if sync_result.get('success', False) else '❌ Failed'}"
    )
    print(
        f"ULL Broadcast: {'✅ Success' if broadcast_result.get('success', False) else '❌ Failed'}"
    )
    print(
        f"Pairing Reinstatement: {'✅ Success' if reinstate_result.get('success', False) else '❌ Failed'}"
    )
    print(
        f"KIP Resync: {'✅ Success' if kip_result.get('success', False) else '❌ Failed'}"
    )
    print(f"Results File: {output_file}")
    print("=" * 80 + "\n")

    return results


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\n\nExecution interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n\nFATAL ERROR: {str(e)}")
        import traceback

        traceback.print_exc()
        sys.exit(1)
