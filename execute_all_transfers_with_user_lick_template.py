#!/usr/bin/env python3

import base64
import hashlib
import hmac
import json
import os
import subprocess
import uuid
from datetime import datetime, timezone

import requests
from azure.identity import DefaultAzureCredential
from azure.keyvault.secrets import SecretClient

VAULT_NAME = "koreconfigsa"
SECRET_NAME = "KORE-LICK-HMAC-KEY"

SPECTROCOIN_API_KEY = (
    "080dcb335426fe26c886818bcce3d9017865b322d9d861508895062d393be9d3f4b01ddbfa482c77"
)
SPECTROCOIN_CLIENT_ID = "korenet"
SPECTROCOIN_CLIENT_SECRET = (
    "Ybe19TZLPhdJhaepvCivEeRkl707WcacczzbJwxafrnYnOi4G76rRaNIdqGSBg92"
)
SPECTROCOIN_DESTINATION_ADDRESS = "0x742d35Cc6634C0532925a3b8D4C9db96590c6C87"
SPECTROCOIN_BTC_ADDRESS = "bc1qqaf334wjnmg2lug4ppyzvr9dlzqryvd46m7fya"

BLACKSTONE_IBAN = "GB13TRWI23080192461400"
BLACKSTONE_SWIFT = "TRWIGB2LXXX"
BLACKSTONE_ACCOUNT = "92461400"
BLACKSTONE_NAME = "Blackstone UK Investigations Limited"


def fetch_hmac_key():
    kv_url = f"https://{VAULT_NAME}.vault.azure.net"
    client = SecretClient(vault_url=kv_url, credential=DefaultAzureCredential())
    secret_value = client.get_secret(SECRET_NAME).value
    try:
        return base64.b64decode(secret_value)  # secret stored as base64
    except Exception:
        return secret_value.encode()  # secret stored as plain string


def generate_signature(body: str, timestamp: str, encoding: str) -> str:
    key = fetch_hmac_key()
    signing_string = body + timestamp
    sig_bytes = hmac.new(key, signing_string.encode(), hashlib.sha256).digest()
    if encoding == "base64":
        return base64.b64encode(sig_bytes).decode()
    return sig_bytes.hex()  # default hex


def call_api(api_url, body_dict, description):
    body = json.dumps(body_dict, separators=(",", ":"))  # compact JSON
    ts = str(int(datetime.now(timezone.utc).timestamp()))  # current UNIX ts

    sentinel_trace = str(uuid.uuid4())
    krpt_route = "fabric-prod-route-01"
    idempotency_key = str(uuid.uuid4())
    audit_tags = "production-test"

    print(f"\n🚀 EXECUTING {description}")
    print("=" * 60)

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
            f"idempotency_key: {idempotency_key}",
            "-H",
            f"audit_tags: {audit_tags}",
            "-d",
            body,
        ]

        print(f"\n=== Trying {encoding.upper()} signature ===")
        print("Signature:", sig[:20] + "...")
        print("Trace ID:", sentinel_trace)
        print(f"API URL: {api_url}")

        result = subprocess.run(curl_cmd, capture_output=True, text=True)
        print("Response:\n", result.stdout.strip())

        if "HTTP 2" in result.stdout and any(
            code in result.stdout for code in ["200", "201", "202"]
        ):
            print(f"✅ {description} SUCCESSFUL with {encoding.upper()} encoding!")
            return True, result.stdout
        elif "HTTP 4" in result.stdout or "HTTP 5" in result.stdout:
            print(f"❌ {description} FAILED with {encoding.upper()} encoding")
        else:
            print(
                f"⚠️ {description} - Unexpected response with {encoding.upper()} encoding"
            )

    return False, None


def execute_5m_usdt_spectrocoin_transfer():
    """Execute 5M USDT transfer to SpectroCoin via Vale liquidity bridge"""

    reference_id = f"SPEC-USDT-{int(datetime.now(timezone.utc).timestamp())}-{str(uuid.uuid4())[:8].upper()}"

    payload = {
        "amount": 5000000,
        "currency": "USDT",
        "sourceVaultId": "vale-liquidity-bridge",
        "destinationAddress": SPECTROCOIN_DESTINATION_ADDRESS,
        "destinationTag": "SpectroCoin-USDT-Transfer",
        "description": "5M USDT transfer to SpectroCoin via Vale liquidity bridge",
        "referenceId": reference_id,
        "exchangeApiKey": SPECTROCOIN_API_KEY,
        "exchangeClientId": SPECTROCOIN_CLIENT_ID,
        "exchangeClientSecret": SPECTROCOIN_CLIENT_SECRET,
        "btcAddress": SPECTROCOIN_BTC_ADDRESS,
        "signers": ["bryan-maiden", "general-benjii"],
        "requiresMultiSig": True,
        "blockchainMode": "PRODUCTION",
        "transferType": "EXTERNAL_EXCHANGE",
        "exchangeName": "SpectroCoin",
    }

    endpoints = [
        "https://api.korenet.cloud/api/transfer/crypto-transfer",
        "https://api.korenet.cloud/api/transfer/liquidity-bridge",
        "https://lick.korenet.cloud/api/transfer/crypto",
        "https://api.korenet.cloud/api/lick/transfer/crypto",
    ]

    for endpoint in endpoints:
        print(f"\n🔄 Trying endpoint: {endpoint}")
        success, response = call_api(
            endpoint, payload, "5M USDT TRANSFER TO SPECTROCOIN"
        )
        if success:
            return success, response

    return False, None


def execute_5m_usd_spectrocoin_transfer():
    """Execute 5M USD transfer to SpectroCoin (converted to USDT) via Vale liquidity bridge"""

    reference_id = f"SPEC-USD-{int(datetime.now(timezone.utc).timestamp())}-{str(uuid.uuid4())[:8].upper()}"

    payload = {
        "amount": 5000000,
        "currency": "USD",
        "targetCurrency": "USDT",
        "sourceVaultId": "vale-liquidity-bridge",
        "destinationAddress": SPECTROCOIN_DESTINATION_ADDRESS,
        "destinationTag": "SpectroCoin-USD-to-USDT-Transfer",
        "description": "5M USD transfer to SpectroCoin (converted to USDT) via Vale liquidity bridge",
        "referenceId": reference_id,
        "exchangeApiKey": SPECTROCOIN_API_KEY,
        "exchangeClientId": SPECTROCOIN_CLIENT_ID,
        "exchangeClientSecret": SPECTROCOIN_CLIENT_SECRET,
        "btcAddress": SPECTROCOIN_BTC_ADDRESS,
        "signers": ["bryan-maiden", "general-benjii"],
        "requiresMultiSig": True,
        "blockchainMode": "PRODUCTION",
        "transferType": "EXTERNAL_EXCHANGE",
        "exchangeName": "SpectroCoin",
        "conversionRequired": True,
    }

    endpoints = [
        "https://api.korenet.cloud/api/transfer/crypto-transfer",
        "https://api.korenet.cloud/api/transfer/liquidity-bridge",
        "https://lick.korenet.cloud/api/transfer/crypto",
        "https://api.korenet.cloud/api/lick/transfer/crypto",
    ]

    for endpoint in endpoints:
        print(f"\n🔄 Trying endpoint: {endpoint}")
        success, response = call_api(
            endpoint, payload, "5M USD TRANSFER TO SPECTROCOIN"
        )
        if success:
            return success, response

    return False, None


def execute_250k_gbp_blackstone_transfer():
    """Execute 250k GBP transfer to Blackstone UK Investigations via Wise"""

    reference_id = f"BLCK-GBP-{int(datetime.now(timezone.utc).timestamp())}-{str(uuid.uuid4())[:8].upper()}"

    payload = {
        "amount": 250000,
        "currency": "GBP",
        "sourceVaultId": "vale-liquidity-bridge",
        "beneficiaryName": BLACKSTONE_NAME,
        "beneficiaryIban": BLACKSTONE_IBAN,
        "beneficiarySwift": BLACKSTONE_SWIFT,
        "beneficiaryAccount": BLACKSTONE_ACCOUNT,
        "description": "250k GBP transfer to Blackstone UK Investigations via Wise",
        "referenceId": reference_id,
        "signers": ["bryan-maiden", "general-benjii"],
        "requiresMultiSig": True,
        "transferType": "WISE_GBP",
        "routingMethod": "WISE",
        "complianceRequired": True,
    }

    endpoints = [
        "https://api.korenet.cloud/api/transfer/wise-transfer",
        "https://api.korenet.cloud/api/transfer/bank-transfer",
        "https://lick.korenet.cloud/api/transfer/wise",
        "https://api.korenet.cloud/api/lick/transfer/wise",
    ]

    for endpoint in endpoints:
        print(f"\n🔄 Trying endpoint: {endpoint}")
        success, response = call_api(
            endpoint, payload, "250K GBP TRANSFER TO BLACKSTONE"
        )
        if success:
            return success, response

    return False, None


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
    print("🎯 EXECUTING ALL TRANSFERS WITH LICK AUTHENTICATION")
    print("=" * 80)
    print(f"⏰ Started at: {datetime.now(timezone.utc).isoformat()}Z")
    print()

    print("🔐 Testing Azure Key Vault LICK HMAC key retrieval...")
    try:
        lick_hmac_key = fetch_hmac_key()
        print(f"✅ Successfully retrieved LICK HMAC key ({len(lick_hmac_key)} bytes)")
    except Exception as e:
        print(f"❌ Failed to retrieve LICK HMAC key: {e}")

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

    results = {}

    print("\n" + "=" * 80)
    success, response = execute_5m_usdt_spectrocoin_transfer()
    results["5M USDT"] = "✅ SUCCESS" if success else "❌ FAILED"

    print("\n" + "=" * 80)
    success, response = execute_5m_usd_spectrocoin_transfer()
    results["5M USD"] = "✅ SUCCESS" if success else "❌ FAILED"

    print("\n" + "=" * 80)
    success, response = execute_250k_gbp_blackstone_transfer()
    results["250K GBP"] = "✅ SUCCESS" if success else "❌ FAILED"

    print("\n" + "=" * 80)
    print("🎉 FINAL TRANSFER EXECUTION SUMMARY")
    print("=" * 80)
    for transfer, status in results.items():
        print(f"   {transfer}: {status}")

    all_successful = all("SUCCESS" in status for status in results.values())

    if all_successful:
        print("\n🎉 ALL TRANSFERS COMPLETED SUCCESSFULLY!")
        print("🔐 LICK authentication successful for all transfers")
    else:
        print("\n💥 SOME TRANSFERS FAILED!")
        print("❌ Check authentication or endpoint issues")

    print(f"\n⏰ Completed at: {datetime.now(timezone.utc).isoformat()}Z")

    return all_successful


if __name__ == "__main__":
    success = main()
    if not success:
        print("\n💥 TRANSFER EXECUTION FAILED - CHECK LOGS ABOVE")
        exit(1)
    else:
        print("\n🎉 ALL TRANSFERS EXECUTED SUCCESSFULLY WITH LICK AUTHENTICATION!")
        exit(0)
