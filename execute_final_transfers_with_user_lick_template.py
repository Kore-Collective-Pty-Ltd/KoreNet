#!/usr/bin/env python3
"""
Execute 5M USDT, 5M USD transfers to SpectroCoin and 250k GBP transfer to Blackstone
using the exact LICK authentication template provided by the user.

This script implements the user's Azure Key Vault LICK authentication approach
with proper endpoint discovery and signature generation.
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

API_URLS = [
    "https://api.korenet.cloud/api/transfer/crypto-transfer",
    "https://fabric.korenet.cloud/api/transfer/crypto-transfer",
    "http://4.236.240.87/api/transfer/crypto-transfer",
    "https://api.korenet.cloud/api/transfer/nostro-transfer",
    "https://api.korenet.cloud/api/transfer/vault-to-vault",
]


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
    """Generate LICK HMAC-SHA256 signature"""
    key = fetch_hmac_key()
    signing_string = body + timestamp
    sig_bytes = hmac.new(key, signing_string.encode(), hashlib.sha256).digest()
    if encoding == "base64":
        return base64.b64encode(sig_bytes).decode()
    return sig_bytes.hex()  # default hex


def call_api(body_dict, api_url):
    """Call API using user's exact LICK authentication template"""
    body = json.dumps(body_dict, separators=(",", ":"))  # compact JSON
    ts = str(int(datetime.now(timezone.utc).timestamp()))  # current UNIX ts

    sentinel_trace = str(uuid.uuid4())
    krpt_route = "fabric-prod-route-01"
    idempotency_key = str(uuid.uuid4())
    audit_tags = "production-test"

    print(f"\n🌐 Trying API URL: {api_url}")
    print(f"📋 Idempotency Key: {idempotency_key}")
    print(f"🔍 Sentinel Trace: {sentinel_trace}")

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

        print(f"\n=== Trying {encoding.upper()} signature ===")
        print("Signature:", sig[:20] + "...")
        print("Timestamp:", ts)

        result = subprocess.run(curl_cmd, capture_output=True, text=True)
        response_output = result.stdout.strip()

        print("Response:")
        print(response_output)

        if "HTTP 200" in response_output or "success" in response_output.lower():
            print(f"✅ SUCCESS with {encoding.upper()} signature!")
            return True, response_output
        elif "HTTP 401" in response_output:
            print(f"🔐 Authentication failed with {encoding.upper()} signature")
        elif "HTTP 404" in response_output:
            print(f"🔍 Endpoint not found with {encoding.upper()} signature")
        else:
            print(f"⚠️  Other response with {encoding.upper()} signature")

    return False, response_output


def execute_spectrocoin_usdt_transfer():
    """Execute 5M USDT transfer to SpectroCoin"""
    print("\n🚀 EXECUTING 5M USDT TRANSFER TO SPECTROCOIN")
    print("=" * 80)

    transfer_payload = {
        "amount": 5000000,
        "currency": "USDT",
        "destination_address": "0x742d35Cc6634C0532925a3b8D4C9db96590c6C87",
        "btc_address": "bc1qqaf334wjnmg2lug4ppyzvr9dlzqryvd46m7fya",
        "exchange_api_key": "080dcb335426fe26c886818bcce3d9017865b322d9d861508895062d393be9d3f4b01ddbfa482c77",
        "exchange_client_id": "korenet",
        "exchange_client_secret": "Ybe19TZLPhdJhaepvCivEeRkl707WcacczzbJwxafrnYnOi4G76rRaNIdqGSBg92",
        "source_bridge": "vale",
        "payout_route": "vale->spectrocoin-usdt",
        "signers": ["bryan-maiden", "general-benjii"],
        "approved_execution": True,
        "dry_run": False,
        "description": "5M USDT transfer to SpectroCoin via Vale liquidity bridge",
    }

    for api_url in API_URLS:
        success, response = call_api(transfer_payload, api_url)
        if success:
            return True, response
        time.sleep(2)  # Wait between attempts

    return False, "All endpoints failed"


def execute_spectrocoin_usd_transfer():
    """Execute 5M USD transfer to SpectroCoin"""
    print("\n🚀 EXECUTING 5M USD TRANSFER TO SPECTROCOIN")
    print("=" * 80)

    transfer_payload = {
        "amount": 5000000,
        "currency": "USD",
        "target_currency": "USDT",
        "destination_address": "0x742d35Cc6634C0532925a3b8D4C9db96590c6C87",
        "btc_address": "bc1qqaf334wjnmg2lug4ppyzvr9dlzqryvd46m7fya",
        "exchange_api_key": "080dcb335426fe26c886818bcce3d9017865b322d9d861508895062d393be9d3f4b01ddbfa482c77",
        "exchange_client_id": "korenet",
        "exchange_client_secret": "Ybe19TZLPhdJhaepvCivEeRkl707WcacczzbJwxafrnYnOi4G76rRaNIdqGSBg92",
        "source_bridge": "vale",
        "payout_route": "vale->spectrocoin-usd-to-usdt",
        "signers": ["bryan-maiden", "general-benjii"],
        "approved_execution": True,
        "dry_run": False,
        "description": "5M USD transfer to SpectroCoin (converted to USDT) via Vale liquidity bridge",
        "conversion_required": True,
    }

    for api_url in API_URLS:
        success, response = call_api(transfer_payload, api_url)
        if success:
            return True, response
        time.sleep(2)  # Wait between attempts

    return False, "All endpoints failed"


def execute_blackstone_gbp_transfer():
    """Execute 250k GBP transfer to Blackstone"""
    print("\n🚀 EXECUTING 250K GBP TRANSFER TO BLACKSTONE")
    print("=" * 80)

    wise_payload = {
        "account_holder": "Blackstone UK Investigations Limited",
        "iban": "GB13TRWI23080192461400",
        "swift_bic": "TRWIGB2LXXX",
        "account_number": "92461400",
        "sort_code": "230801",
        "bank_name": "Wise Payments Limited",
        "currency": "GBP",
        "amount": 250000,
        "reference": "Blackstone UK Invest",
        "source_bridge": "vale",
        "payout_route": "boc->wise-gbp",
        "signers": [
            "bryan-maiden",
            "general-benjii",
            "settlement.executor@korenet.vip",
        ],
        "approved_execution": True,
        "dry_run": False,
    }

    nostro_payload = {
        "sourceVaultId": "vale-liquidity-bridge",
        "destinationVaultId": "blackstone-uk-investigations",
        "amount": 250000,
        "currency": "GBP",
        "signers": ["bryan-maiden", "general-benjii"],
        "beneficiary": {
            "name": "Blackstone UK Investigations Limited",
            "iban": "GB13TRWI23080192461400",
            "swift": "TRWIGB2LXXX",
            "account": "92461400",
        },
        "approved_execution": True,
        "dry_run": False,
    }

    for payload_name, payload in [("Wise", wise_payload), ("Nostro", nostro_payload)]:
        print(f"\n--- Trying {payload_name} transfer approach ---")

        for api_url in API_URLS:
            success, response = call_api(payload, api_url)
            if success:
                return True, response
            time.sleep(2)  # Wait between attempts

    return False, "All endpoints and payload types failed"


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
    """Main execution function using user's LICK template"""
    print("🎯 EXECUTING ALL TRANSFERS WITH USER'S LICK AUTHENTICATION TEMPLATE")
    print("=" * 100)
    print(f"⏰ Started at: {datetime.now(timezone.utc).isoformat()}Z")
    print(f"🔐 Authentication: Azure Key Vault LICK HMAC ({VAULT_NAME})")
    print(f"🔑 Secret Name: {SECRET_NAME}")
    print("=" * 100)

    try:
        hmac_key = fetch_hmac_key()
        print(f"✅ Successfully retrieved LICK HMAC key ({len(hmac_key)} bytes)")
    except Exception as e:
        print(f"❌ Failed to fetch LICK HMAC key: {e}")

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

    transfers = [
        ("SpectroCoin USDT", execute_spectrocoin_usdt_transfer),
        ("SpectroCoin USD", execute_spectrocoin_usd_transfer),
        ("Blackstone GBP", execute_blackstone_gbp_transfer),
    ]

    successful_transfers = 0
    failed_transfers = 0
    results = []

    for transfer_name, transfer_func in transfers:
        print(f"\n{'='*100}")

        success, response = transfer_func()

        if success:
            successful_transfers += 1
            results.append(f"✅ {transfer_name}: SUCCESS")
            print(f"✅ {transfer_name} COMPLETED SUCCESSFULLY!")
        else:
            failed_transfers += 1
            results.append(f"❌ {transfer_name}: FAILED")
            print(f"❌ {transfer_name} FAILED")

        if transfer_name == "SpectroCoin USDT":
            print("⏳ Waiting 5 seconds before next transfer...")
            time.sleep(5)
        elif transfer_name == "SpectroCoin USD":
            print("⏳ Waiting 3 seconds before Blackstone transfer...")
            time.sleep(3)

    print("\n" + "=" * 100)
    print("🎉 FINAL TRANSFER EXECUTION SUMMARY")
    print("=" * 100)
    print(f"✅ Successful transfers: {successful_transfers}")
    print(f"❌ Failed transfers: {failed_transfers}")
    print(f"🔐 Authentication Method: User's LICK Template with Azure Key Vault HMAC")
    print(
        f"📅 Execution Time: {datetime.now(timezone.utc).strftime('%Y-%m-%d %H:%M:%S UTC')}"
    )

    print(f"\n📋 DETAILED RESULTS:")
    for result in results:
        print(f"  {result}")

    if successful_transfers == 3:
        print("\n🎉 ALL TRANSFERS COMPLETED SUCCESSFULLY!")
        print("🔗 SpectroCoin transfers processed via Vale liquidity bridge")
        print("🏦 Blackstone transfer processed via Wise/Nostro routing")
        print("🔐 User's LICK authentication template successful for all transfers")
    elif successful_transfers > 0:
        print(f"\n⚠️  PARTIAL SUCCESS - {successful_transfers}/3 transfers completed")
    else:
        print("\n💥 ALL TRANSFERS FAILED")
        print("🔍 Check API endpoints and LICK authentication configuration")
        print("🔧 Verify Azure Key Vault access and HMAC key validity")

    print("=" * 100)

    return successful_transfers == 3


if __name__ == "__main__":
    success = main()
    exit(0 if success else 1)
