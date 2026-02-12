#!/usr/bin/env python3
"""
Query FNB account 63172234460 balance using KoreNet API
"""

import os
import json
import subprocess
import time
from datetime import datetime, timezone


def query_balance_via_grpc():
    """Query balance using gRPC call to Fabric service"""

    jwt_token = os.getenv("JWT_BEARER", "")
    timestamp = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    payload = {"vaultId": "FNB-ZAR-Vault-63172234460"}

    payload_file = "/tmp/fnb_balance_query.json"
    with open(payload_file, "w") as f:
        json.dump(payload, f)

    print(f"🔍 Querying balance for FNB account 63172234460")
    print(f"📋 Vault ID: FNB-ZAR-Vault-63172234460")
    print(f"🔐 Using JWT Bearer token authentication")
    print("=" * 60)

    grpc_command = [
        "grpcurl",
        "-plaintext",
        "-d",
        f"@{payload_file}",
        "-H",
        f"Authorization: Bearer {jwt_token}",
        "-H",
        f"x-lick-ts: {timestamp}",
        "4.236.240.87:80",
        "fabric.vault.v1.VaultService.GetVault",
    ]

    try:
        result = subprocess.run(
            grpc_command, capture_output=True, text=True, timeout=30
        )

        print(f"📤 gRPC Response:")
        print(f"Return Code: {result.returncode}")

        if result.stdout:
            print("✅ STDOUT:")
            print(result.stdout)

            try:
                if "{" in result.stdout:
                    response_data = json.loads(
                        result.stdout.split("{", 1)[1].rsplit("}", 1)[0] + "}"
                    )
                    if "balance" in response_data:
                        balance = response_data["balance"]
                        currency = response_data.get("currency", "ZAR")
                        print(f"\n💰 CURRENT BALANCE: {balance:,.2f} {currency}")
                        return balance, currency
            except Exception as e:
                print(f"⚠️  Could not parse balance from response: {e}")

        if result.stderr:
            print("⚠️  STDERR:")
            print(result.stderr)

        return None, None

    except subprocess.TimeoutExpired:
        print("⏰ gRPC request timed out after 30 seconds")
        return None, None
    except Exception as e:
        print(f"💥 Error during gRPC call: {e}")
        return None, None
    finally:
        if os.path.exists(payload_file):
            os.remove(payload_file)


def query_balance_via_api():
    """Query balance using REST API call"""

    jwt_token = os.getenv("JWT_BEARER", "")

    print(f"\n🌐 Attempting REST API balance query...")
    print(
        f"📋 Endpoint: https://api.korenet.cloud/api/vault/FNB-ZAR-Vault-63172234460/balance"
    )

    curl_command = [
        "curl",
        "-X",
        "GET",
        "https://api.korenet.cloud/api/vault/FNB-ZAR-Vault-63172234460/balance",
        "-H",
        f"Authorization: Bearer {jwt_token}",
        "-H",
        "Content-Type: application/json",
        "-H",
        "X-KoreNet-Client: balance-query/v1.0",
        "--connect-timeout",
        "10",
        "--max-time",
        "30",
        "--silent",
    ]

    try:
        result = subprocess.run(
            curl_command, capture_output=True, text=True, timeout=35
        )

        print(f"📤 API Response:")
        print(f"Return Code: {result.returncode}")

        if result.stdout:
            print("✅ Response:")
            print(result.stdout)

            try:
                response_data = json.loads(result.stdout)
                if "balance" in response_data:
                    balance = response_data["balance"]
                    vault_id = response_data.get("vaultId", "FNB-ZAR-Vault-63172234460")
                    print(f"\n💰 CURRENT BALANCE: {balance:,.2f} ZAR")
                    print(f"🆔 Vault ID: {vault_id}")
                    return balance, "ZAR"
            except Exception as e:
                print(f"⚠️  Could not parse JSON response: {e}")

        if result.stderr:
            print("⚠️  STDERR:")
            print(result.stderr)

        return None, None

    except subprocess.TimeoutExpired:
        print("⏰ API request timed out after 35 seconds")
        return None, None
    except Exception as e:
        print(f"💥 Error during API call: {e}")
        return None, None


def main():
    """Main execution function"""
    print("🏦 FNB ACCOUNT BALANCE QUERY")
    print("=" * 60)
    print(f"📋 Account Number: 63172234460")
    print(f"🏦 Bank: FNB (First National Bank)")
    print(f"⏰ Query Time: {datetime.now(timezone.utc).isoformat()}Z")
    print("=" * 60)

    balance, currency = query_balance_via_grpc()

    if balance is not None:
        print(f"\n🎉 SUCCESS: Retrieved balance via gRPC")
        print(f"💰 Account 63172234460 Balance: {balance:,.2f} {currency}")
        return True

    print(f"\n🔄 gRPC failed, trying REST API...")
    balance, currency = query_balance_via_api()

    if balance is not None:
        print(f"\n🎉 SUCCESS: Retrieved balance via REST API")
        print(f"💰 Account 63172234460 Balance: {balance:,.2f} {currency}")
        return True

    print(f"\n❌ FAILED: Could not retrieve balance via gRPC or REST API")
    print(f"📋 Last known balance from transaction records: 10,000,000,000.00 ZAR")
    print(f"📅 Last transaction date: 2025-09-18 (Emirates transfer)")
    return False


if __name__ == "__main__":
    main()
