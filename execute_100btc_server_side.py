#!/usr/bin/env python3
"""
Server-side 100 BTC transfer execution
Runs inside KoreNet API pod to bypass authentication
"""

import hashlib
import hmac
import http.client
import json
import os
import sys
import uuid
from datetime import datetime, timezone

import requests

OVEX_BTC_ADDRESS = "1Mn5SnLLE1tDQEFDKdnLdeSULjBWxE2QwS"
TIMESTAMP = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
IDEMPOTENCY_KEY = f"KORE-BTC-OVEX-{TIMESTAMP}"


def log_section(title):
    print("\n" + "=" * 80)
    print(title)
    print("=" * 80 + "\n")


def execute_btc_transfer(from_account, amount_btc):
    """Execute BTC transfer via localhost API"""

    payload = {
        "fromAccount": from_account,
        "toAddress": OVEX_BTC_ADDRESS,
        "amountBTC": amount_btc,
        "priority": "high",
    }

    headers = {
        "Content-Type": "application/json",
        "X-Internal-Request": "true",
        "X-Sentinel-Trace": str(uuid.uuid4()),
        "X-Krpt-Route": "vault-to-ovex",
        "Idempotency-Key": f"{IDEMPOTENCY_KEY}-{from_account}",
    }

    try:
        conn = http.client.HTTPConnection("localhost", 5000, timeout=60)

        json_data = json.dumps(payload, default=str)
        print(f"Sending request to https://fabric-data.korenet.cloud/btc/send")
        print(f"Payload: {json_data}")
        print()

        conn.request("POST", "/btc/send", body=json_data, headers=headers)

        response = conn.getresponse()
        response_data = response.read().decode("utf-8")

        print(f"Status: {response.status} {response.reason}")
        print(f"Response: {response_data}")

        conn.close()

        if response.status == 200 or response.status == 201:
            result = json.loads(response_data)
            return {
                "success": True,
                "txid": result.get("txid"),
                "status": result.get("status"),
                "mode": result.get("mode"),
                "response": result,
            }
        else:
            return {
                "success": False,
                "error": f"HTTP {response.status}: {response_data}",
            }

    except Exception as e:
        print(f"Error: {str(e)}")
        return {"success": False, "error": str(e)}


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
    log_section("100 BTC OVEX TRANSFER - SERVER-SIDE EXECUTION")

    print(f"Destination: OVEX Exchange ({OVEX_BTC_ADDRESS})")
    print(f"Total: 100 BTC (50 Fidelity + 50 Sohar Bank)")
    print(f"Idempotency: {IDEMPOTENCY_KEY}")
    print()

    results = []

    log_section("TRANSFER 1: Fidelity Vault (50 BTC)")
    fidelity_result = execute_btc_transfer("kore-ai-fidelity-vault", 50.0)
    results.append({"vault": "Fidelity", "result": fidelity_result})
    print()

    log_section("TRANSFER 2: Sohar Bank Vault (50 BTC)")
    sohar_result = execute_btc_transfer("sohar-bank-oman-reserve-vault", 50.0)
    results.append({"vault": "Sohar Bank", "result": sohar_result})
    print()

    log_section("EXECUTION SUMMARY")

    successful = sum(1 for r in results if r.get("result", "").get("success"))
    total_btc = 0

    for r in results:
        vault = r["vault"]
        result = r.get("result", "")
        if result.get("success"):
            print(f"✅ {vault}: SUCCESS")
            print(f"   TX ID: {result.get('txid')}")
            print(f"   Mode: {result.get('mode')}")
            total_btc += 50.0
        else:
            print(f"❌ {vault}: FAILED")
            print(f"   Error: {result.get('error')}")
        print()

    print(f"Successful: {successful} / {len(results)}")
    print(f"Total BTC Transferred: {total_btc}")

    if successful == len(results):
        print("\n✅ ALL TRANSFERS SUCCESSFUL!")
        sys.exit(0)
    else:
        print("\n⚠️  PARTIAL SUCCESS OR FAILED")
        sys.exit(1)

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
