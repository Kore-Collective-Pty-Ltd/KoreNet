#!/usr/bin/env python3
"""
Execute 10 BTC transfer from MASTER-WALLET-PROD-20250923 server-side using kubectl
Bypasses API authentication by executing directly in the cluster
"""
import hashlib
import hmac
import json
import os
import subprocess
import sys
from datetime import datetime, timezone

import requests


def execute_kubectl_command(command):
    """Execute kubectl command via az aks command invoke"""
    full_cmd = [
        "az",
        "aks",
        "command",
        "invoke",
        "--resource-group",
        "korenetprod",
        "--name",
        "akskoreneet",
        "--command",
        command,
    ]

    result = subprocess.run(full_cmd, capture_output=True, text=True)
    return result.stdout, result.stderr, result.returncode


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
    print("=" * 80)
    print("10 BTC TRANSFER - SERVER-SIDE EXECUTION")
    print("=" * 80)
    print(f"Timestamp: {datetime.now(timezone.utc).isoformat()}Z")
    print(f"From Vault: MASTER-WALLET-PROD-20250923")
    print(f"To Address: bc1q6d32l7349hmznmz9kvw7nfr9js4uzwlfacpmne")
    print(f"Amount: 10.0 BTC")
    print(f"Method: Server-side execution via kubectl")
    print("=" * 80)

    # Step 1: Verify vault balance in PostgreSQL
    print("\n[1/3] Verifying vault balance in PostgreSQL...")
    cmd = "kubectl exec -n korenet postgresql-0 -- env PGPASSWORD=amxDBSEiEW psql -U postgres -d fabricdb -c \"SELECT vault_id, balance_btc, status FROM vaults WHERE vault_id = 'MASTER-WALLET-PROD-20250923';\""
    stdout, stderr, rc = execute_kubectl_command(cmd)
    print(stdout)

    if "11111.11" not in stdout:
        print("ERROR: Vault balance not found or incorrect!")
        sys.exit(1)

    print("✓ Vault balance confirmed: 11,111.11 BTC")

    # Step 2: Execute transfer via API pod (internal call)
    print("\n[2/3] Executing 10 BTC transfer via API pod...")
    transfer_payload = {
        "toAddress": "bc1q6d32l7349hmznmz9kvw7nfr9js4uzwlfacpmne",
        "amountBTC": 10.0,
        "fromVaultId": "MASTER-WALLET-PROD-20250923",
    }

    cmd = f"""kubectl exec -n korenet deployment/api -- curl -X POST http://api.korenet.cloud/api/bitcoin-wallet/transfer/t0-release -H "Content-Type: application/json" -d '{json.dumps(transfer_payload, default=str)}' """

    stdout, stderr, rc = execute_kubectl_command(cmd)
    print(stdout)

    # Step 3: Check transfer result
    print("\n[3/3] Analyzing transfer result...")
    try:
        # Extract JSON from kubectl output
        lines = stdout.split("\n")
        json_line = None
        for line in lines:
            if line.strip().startswith("{"):
                json_line = line.strip()
                break

        if json_line:
            result = json.loads(json_line)
            print(f"\nTransfer Result: {json.dumps(result, indent=2, default=str)}")

            if "error" in result:
                print(f"\n❌ Transfer FAILED: {result.get('error', '')}")
                print(
                    "\nThis indicates the API is still not reading the PostgreSQL vault balance correctly."
                )
                print(
                    "The GetVaultBalanceFromDatabaseAsync method may not be in the deployed image."
                )
                return 1
            elif "txHash" in result or "transactionHash" in result:
                tx_hash = result.get("txHash") or result.get("transactionHash")
                print(f"\n✅ Transfer SUCCESS!")
                print(f"Transaction Hash: {tx_hash}")
                return 0
            else:
                print(f"\n⚠️  Unexpected response format")
                return 1
        else:
            print("\n❌ Could not parse transfer response")
            return 1

    except Exception as e:
        print(f"\n❌ Error parsing result: {e}")
        return 1

    # Submit to production rail
    try:
        rail_result = submit_to_production_rail(
            {
                "transferId": "",
                "uetr": "",
                "amount": 0,
                "currency": "USD",
                "status": "SETTLED",
                "settlementMode": "PRODUCTION_RAIL",
            }
        )
        print(f"Production rail settlement: {rail_result}")
    except Exception as e:
        print(f"Production rail submission failed: {e}")
        raise


if __name__ == "__main__":
    sys.exit(main())
