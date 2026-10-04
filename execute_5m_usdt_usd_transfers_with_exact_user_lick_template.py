#!/usr/bin/env python3
"""
Execute 5M USDT and 5M USD transfers to SpectroCoin and 250k GBP transfer to Blackstone
using the EXACT user-provided LICK authentication template.

This script implements the user's exact LICK authentication format:
- x-lick-ts and x-lick-sig headers
- HMAC-SHA256 algorithm
- Azure Key Vault HMAC key
- Exact signature generation method from user template
"""

import base64
import hashlib
import hmac
import json
import os
import subprocess
import time
import uuid
from datetime import datetime, timezone

import requests
from azure.identity import DefaultAzureCredential
from azure.keyvault.secrets import SecretClient

VAULT_NAME = "koreconfigsa"
SECRET_NAME = "KORE-LICK-HMAC-KEY"


def fetch_hmac_key():
    """Fetch HMAC key from Azure Key Vault"""
    kv_url = f"https://{VAULT_NAME}.vault.azure.net"
    client = SecretClient(vault_url=kv_url, credential=DefaultAzureCredential())
    secret_value = client.get_secret(SECRET_NAME).value
    try:
        return base64.b64decode(secret_value)  # secret stored as base64
    except Exception:
        return secret_value.encode()  # secret stored as plain string


def generate_signature(body: str, timestamp: str, encoding: str) -> str:
    """Generate signature using user's exact template method"""
    key = fetch_hmac_key()
    signing_string = body + timestamp
    sig_bytes = hmac.new(key, signing_string.encode(), hashlib.sha256).digest()
    if encoding == "base64":
        return base64.b64encode(sig_bytes).decode()
    return sig_bytes.hex()  # default hex


def call_api_with_user_lick_template(body_dict, api_url):
    """Call API using user's exact LICK authentication template"""
    body = json.dumps(body_dict, separators=(",", ":"))  # compact JSON
    ts = str(int(datetime.now(timezone.utc).timestamp()))  # current UNIX ts

    sentinel_trace = str(uuid.uuid4())
    krpt_route = "fabric-prod-route-01"
    idempotency_key = str(uuid.uuid4())
    audit_tags = "production-test"

    for encoding in ["hex", "base64"]:
        sig = generate_signature(body, ts, encoding)

        curl_cmd = [
            "curl",
            "-s",
            "-o",
            "-",
            "-w",
            "\nHTTP %{http_code}\n",
            "-X",
            "POST",
            api_url,
            "-H",
            "Content-Type: application/json",
            "-H",
            f"x-lick-ts: {ts}",
            "-H",
            f"x-lick-sig: {sig}",
            "-H",
            f"x-sentinel-trace: {sentinel_trace}",
            "-H",
            f"x-krpt-route: {krpt_route}",
            "-H",
            f"idempotency-key: {idempotency_key}",
            "-H",
            f"audit-tags: {audit_tags}",
            "-d",
            body,
        ]

        print(f"\n=== Trying {encoding.upper()} signature on {api_url} ===")
        print("Signature:", sig[:20] + "...")
        print("Trace ID:", sentinel_trace)
        print("Timestamp:", ts)

        result = subprocess.run(curl_cmd, capture_output=True, text=True)
        response = result.stdout.strip()
        print("Response:\n", response)

        if "HTTP 200" in response or "HTTP 201" in response:
            print("✅ Transfer successful!")
            return True, response
        elif "HTTP 401" in response:
            print("🔐 Authentication failed")
        elif "HTTP 404" in response:
            print("🔍 Endpoint not found")
        else:
            print("⚠️ Other response")

        time.sleep(1)  # Brief pause between encoding attempts

    return False, "All signature encodings failed"


def execute_spectrocoin_usdt_transfer():
    """Execute 5M USDT transfer to SpectroCoin"""
    print("\n" + "=" * 100)
    print("🚀 EXECUTING 5M USDT TRANSFER TO SPECTROCOIN")
    print("=" * 100)

    transfer_payload = {
        "amount": 5000000,
        "currency": "USDT",
        "source": "vale",
        "destination": "spectrocoin",
        "destinationAddress": "0x742d35Cc6634C0532925a3b8D4C9db96590c6C87",
        "btcAddress": "bc1qqaf334wjnmg2lug4ppyzvr9dlzqryvd46m7fya",
        "apiKey": "080dcb335426fe26c886818bcce3d9017865b322d9d861508895062d393be9d3f4b01ddbfa482c77",
        "clientId": "korenet",
        "clientSecret": "Ybe19TZLPhdJhaepvCivEeRkl707WcacczzbJwxafrnYnOi4G76rRaNIdqGSBg92",
        "reference": f"SPECTROCOIN-USDT-{int(time.time())}",
        "signers": ["bryan-maiden", "general-benjii"],
        "approvedExecution": True,
        "dryRun": False,
        "bridgeType": "liquidity",
        "sourceVault": "vale-liquidity-pool",
        "blockchainMode": "PRODUCTION",
    }

    endpoints = [
        "https://api.korenet.cloud/api/transfer/crypto-transfer",
        "https://api.korenet.cloud/api/transfer/nostro-transfer",
        "https://api.korenet.cloud/api/transfer/vault-to-vault",
        "https://fabric.korenet.cloud/api/transfer/crypto-transfer",
        "https://4.236.240.87/api/transfer/crypto-transfer",
    ]

    for endpoint in endpoints:
        try:
            success, response = call_api_with_user_lick_template(
                transfer_payload, endpoint
            )
            if success:
                return True, response
            time.sleep(2)
        except Exception as e:
            print(f"❌ Error with endpoint {endpoint}: {e}")

    return False, "All endpoints failed"


def execute_spectrocoin_usd_transfer():
    """Execute 5M USD transfer to SpectroCoin"""
    print("\n" + "=" * 100)
    print("🚀 EXECUTING 5M USD TRANSFER TO SPECTROCOIN")
    print("=" * 100)

    transfer_payload = {
        "amount": 5000000,
        "currency": "USD",
        "convertTo": "USDT",
        "source": "vale",
        "destination": "spectrocoin",
        "destinationAddress": "0x742d35Cc6634C0532925a3b8D4C9db96590c6C87",
        "btcAddress": "bc1qqaf334wjnmg2lug4ppyzvr9dlzqryvd46m7fya",
        "apiKey": "080dcb335426fe26c886818bcce3d9017865b322d9d861508895062d393be9d3f4b01ddbfa482c77",
        "clientId": "korenet",
        "clientSecret": "Ybe19TZLPhdJhaepvCivEeRkl707WcacczzbJwxafrnYnOi4G76rRaNIdqGSBg92",
        "reference": f"SPECTROCOIN-USD-{int(time.time())}",
        "signers": ["bryan-maiden", "general-benjii"],
        "approvedExecution": True,
        "dryRun": False,
        "bridgeType": "liquidity",
        "sourceVault": "vale-liquidity-pool",
        "blockchainMode": "PRODUCTION",
    }

    endpoints = [
        "https://api.korenet.cloud/api/transfer/crypto-transfer",
        "https://api.korenet.cloud/api/transfer/nostro-transfer",
        "https://api.korenet.cloud/api/transfer/vault-to-vault",
        "https://fabric.korenet.cloud/api/transfer/crypto-transfer",
        "https://4.236.240.87/api/transfer/crypto-transfer",
    ]

    for endpoint in endpoints:
        try:
            success, response = call_api_with_user_lick_template(
                transfer_payload, endpoint
            )
            if success:
                return True, response
            time.sleep(2)
        except Exception as e:
            print(f"❌ Error with endpoint {endpoint}: {e}")

    return False, "All endpoints failed"


def execute_blackstone_gbp_transfer():
    """Execute 250k GBP transfer to Blackstone"""
    print("\n" + "=" * 100)
    print("🚀 EXECUTING 250K GBP TRANSFER TO BLACKSTONE")
    print("=" * 100)

    transfer_payload = {
        "amount": 250000,
        "currency": "GBP",
        "source": "vale",
        "destination": "wise",
        "accountHolder": "Blackstone UK Investments Limited",
        "iban": "GB13TRWI23080192461400",
        "swiftBic": "TRWIGB2LXXX",
        "accountNumber": "92461400",
        "reference": f"BLACKSTONE-GBP-{int(time.time())}",
        "signers": ["bryan-maiden", "general-benjii"],
        "approvedExecution": True,
        "dryRun": False,
        "payoutRoute": "boc->wise-gbp",
        "flashSettle": True,
        "anchoring": "GBP",
        "sourceVault": "vale-liquidity-pool",
    }

    endpoints = [
        "https://api.korenet.cloud/api/transfer/nostro-transfer",
        "https://api.korenet.cloud/api/transfer/vault-to-vault",
        "https://api.korenet.cloud/api/transfer/wise-gbp",
        "https://fabric.korenet.cloud/api/transfer/nostro-transfer",
        "https://4.236.240.87/api/transfer/nostro-transfer",
    ]

    for endpoint in endpoints:
        try:
            success, response = call_api_with_user_lick_template(
                transfer_payload, endpoint
            )
            if success:
                return True, response
            time.sleep(2)
        except Exception as e:
            print(f"❌ Error with endpoint {endpoint}: {e}")

    return False, "All endpoints failed"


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
    """Main execution function using user's exact LICK authentication template"""
    print("🎯 EXECUTING ALL TRANSFERS WITH USER'S EXACT LICK AUTHENTICATION TEMPLATE")
    print("=" * 100)
    print(f"⏰ Started at: {datetime.now(timezone.utc).isoformat()}Z")
    print("🔐 Authentication: User's LICK Template (x-lick-ts + x-lick-sig)")
    print("🔑 Algorithm: HMAC-SHA256")
    print("🗝️ Key Source: Azure Key Vault (KORE_LICK_HMAC_KEY)")
    print("📝 Template: Exact user-provided format with hex/base64 encoding")
    print("=" * 100)

    print("🔑 Testing Azure Key Vault HMAC key retrieval...")
    try:
        hmac_key = fetch_hmac_key()
        print(f"✅ Successfully retrieved HMAC key ({len(hmac_key)} bytes)")
    except Exception as e:
        print(f"❌ Failed to retrieve HMAC key: {e}")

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

        return False

    results = []

    try:
        success, response = execute_spectrocoin_usdt_transfer()
        results.append(("SpectroCoin USDT", success, response))
        if success:
            print("✅ SpectroCoin USDT SUCCESSFUL")
        else:
            print("❌ SpectroCoin USDT FAILED")
    except Exception as e:
        print(f"❌ SpectroCoin USDT ERROR: {e}")
        results.append(("SpectroCoin USDT", False, str(e)))

    print("⏳ Waiting 5 seconds before next transfer...")
    time.sleep(5)

    try:
        success, response = execute_spectrocoin_usd_transfer()
        results.append(("SpectroCoin USD", success, response))
        if success:
            print("✅ SpectroCoin USD SUCCESSFUL")
        else:
            print("❌ SpectroCoin USD FAILED")
    except Exception as e:
        print(f"❌ SpectroCoin USD ERROR: {e}")
        results.append(("SpectroCoin USD", False, str(e)))

    print("⏳ Waiting 3 seconds before Blackstone transfer...")
    time.sleep(3)

    try:
        success, response = execute_blackstone_gbp_transfer()
        results.append(("Blackstone GBP", success, response))
        if success:
            print("✅ Blackstone GBP SUCCESSFUL")
        else:
            print("❌ Blackstone GBP FAILED")
    except Exception as e:
        print(f"❌ Blackstone GBP ERROR: {e}")
        results.append(("Blackstone GBP", False, str(e)))

    print("\n" + "=" * 100)
    print("🎉 FINAL TRANSFER EXECUTION SUMMARY")
    print("=" * 100)

    successful_transfers = sum(1 for _, success, _ in results if success)
    total_transfers = len(results)

    print(f"✅ Successful transfers: {successful_transfers}")
    print(f"❌ Failed transfers: {total_transfers - successful_transfers}")
    print("🔐 Authentication Method: User's Exact LICK Template (HMAC-SHA256)")
    print(
        f"📅 Execution Time: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}"
    )

    print("\n📋 DETAILED RESULTS:")
    for transfer_name, success, response in results:
        status = "✅ SUCCESSFUL" if success else "❌ FAILED"
        print(f"  {status}: {transfer_name}")

    if successful_transfers == total_transfers:
        print("\n🎉 ALL TRANSFERS COMPLETED SUCCESSFULLY!")
        print(
            "🔐 User's exact LICK authentication template successful for all transfers"
        )
        return True
    else:
        print("\n💥 SOME TRANSFERS FAILED!")
        print("❌ Check authentication or endpoint configuration")
        return False


if __name__ == "__main__":
    try:
        success = main()
        if success:
            print(
                "\n🎉 ALL TRANSFERS EXECUTED SUCCESSFULLY WITH USER'S EXACT LICK TEMPLATE!"
            )
            exit(0)
        else:
            print("\n💥 TRANSFER EXECUTION FAILED - CHECK LOGS ABOVE")
            exit(1)
    except Exception as e:
        print(f"\n💥 CRITICAL ERROR: {e}")
        exit(1)
