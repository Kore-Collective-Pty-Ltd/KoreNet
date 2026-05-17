#!/usr/bin/env python3
"""
Execute 4 x 1.7 Trillion EUR S2S IBAN Transfers - Try Base64 Signature
Testing if server accepts base64-encoded HMAC signature instead of hex
"""

import base64
import hashlib
import hmac
import json
import logging
import os
import time
import uuid
from datetime import datetime, timezone

import requests

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

API_BASE_URL = "https://api.korenet.cloud"
TRANSFER_ENDPOINT = f"{API_BASE_URL}/api/transfer/execute"
HEALTH_ENDPOINT = f"{API_BASE_URL}/health"

JWT_TOKEN = os.getenv("JWT_BEARER", "")

LICK_KEY_BRYAN_MAIDEN = (
    "306acec422fb5697854f89bce9cf2829f243bd6a7df7aca781ad7654a47e6885"
)
KORE_LICK_HMAC_KEY = __import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure()
if not KORE_LICK_HMAC_KEY:
    KORE_from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim
LICK_HMAC_KEY = _lick_shim()
if not LICK_HMAC_KEY:
    raise RuntimeError("LICK HMAC key unavailable from sovereign shim. Refusing to proceed.")
MAHKOTA_VAULT_ID = "MAHKOTA-VAULT-20251018225553"
INVESTEC_NOSTRO = "INVESTEC-NOSTRO-MARJORIE-20B"
TRANSFER_AMOUNT = 1700000000000
CURRENCY = "EUR"

UBS_BENEFICIARY = {
    "name": "Oracle Masterclass",
    "account": "dbe20edc8712ac3e471446db",
    "iban": "CH93 0076 2011 6238 5295 7",
    "swiftBic": "UBSWCHZH80A",
    "bankName": "UBS Switzerland",
    "address": "Europaallee 23, 8004 Zurich, Switzerland",
    "city": "Zurich",
    "country": "Switzerland",
    "postalCode": "8004",
}

REQUIRED_SIGNERS = ["General Benjii", "BW Maiden", "settlement.executor@korenet.vip"]


def to_camel_case(snake_str):
    components = snake_str.split("_")
    return components[0] + "".join(x.title() for x in components[1:])


def dict_to_camel_case(data):
    if isinstance(data, dict):
        return {to_camel_case(k): dict_to_camel_case(v) for k, v in data.items()}
    elif isinstance(data, list):
        return [dict_to_camel_case(item) for item in data]
    else:
        return data


def canonicalize_json(payload_dict):
    camel_case_dict = dict_to_camel_case(payload_dict)
    return json.dumps(camel_case_dict, separators=(",", ":"), ensure_ascii=True)


def generate_lick_signature_variants(body_str, timestamp_seconds, key_string):
    """Generate both hex and base64 signature variants"""
    key = key_string.encode("utf-8")
    message = f"{body_str}\n{timestamp_seconds}".encode("utf-8")
    hmac_bytes = hmac.new(key, message, hashlib.sha256).digest()

    hex_sig = hmac_bytes.hex().lower()
    base64_sig = base64.b64encode(hmac_bytes).decode("utf-8")

    return hex_sig, base64_sig


def try_transfer(payment_number, key_name, key_value, signer_id, sig_format):
    """Try a single transfer with specific key and signature format"""
    logger.info(f"\n{'='*80}")
    logger.info(
        f"🧪 TEST {payment_number}: {key_name} + {sig_format} + signer={signer_id}"
    )
    logger.info(f"{'='*80}")

    uetr = str(uuid.uuid4())
    kore_id = f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}"

    payload = {
        "kore_id": kore_id,
        "uetr": uetr,
        "amount": TRANSFER_AMOUNT,
        "currency": CURRENCY,
        "originator_name": "Mahkota Ledger Sovereign Perpetual Vault",
        "originator_account": INVESTEC_NOSTRO,
        "beneficiary_name": UBS_BENEFICIARY["name"],
        "beneficiary_account": UBS_BENEFICIARY["account"],
        "beneficiary_iban": UBS_BENEFICIARY["iban"],
        "beneficiary_swift_bic": UBS_BENEFICIARY["swiftBic"],
        "beneficiary_address": UBS_BENEFICIARY["address"],
        "reference": f"S2S IBAN Transfer TEST - Mahkota to UBS Switzerland - {kore_id}",
        "priority": "COMPLIANCE",
        "require_aml_check": True,
        "require_sanctions_screening": True,
        "use_escrow": False,
        "flash_settlement": True,
        "signers": REQUIRED_SIGNERS,
    }

    canonical_json = canonicalize_json(payload)

    try:
        health_resp = requests.get(HEALTH_ENDPOINT, timeout=5)
        server_date = health_resp.headers.get("Date")
        if server_date:
            from email.utils import parsedate_to_datetime

            server_time = parsedate_to_datetime(server_date)
            timestamp_seconds = int(server_time.timestamp())
        else:
            timestamp_seconds = int(time.time())
    except:
        timestamp_seconds = int(time.time())

    hex_sig, base64_sig = generate_lick_signature_variants(
        canonical_json, timestamp_seconds, key_value
    )

    lick_sig = base64_sig if sig_format == "base64" else hex_sig

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {JWT_TOKEN}",
        "x-lick-ts": str(timestamp_seconds),
        "x-lick-sig": lick_sig,
        "x-lick-signer": signer_id,
        "x-sentinel-trace": str(uuid.uuid4()),
        "Idempotency-Key": str(uuid.uuid4()),
    }

    logger.info(f"   Key: {key_name}")
    logger.info(f"   Signer: {signer_id}")
    logger.info(f"   Signature format: {sig_format}")
    logger.info(f"   Signature: {lick_sig[:30]}...")

    try:
        response = requests.post(
            TRANSFER_ENDPOINT, data=canonical_json, headers=headers, timeout=180
        )

        logger.info(f"   Response: {response.status_code}")

        if response.status_code in [200, 201]:
            logger.info(f"   ✅ SUCCESS!")
            return {
                "test": payment_number,
                "status": "SUCCESS",
                "key": key_name,
                "format": sig_format,
                "signer": signer_id,
            }
        else:
            logger.info(f"   ❌ FAILED: {response.text[:200]}")
            return {
                "test": payment_number,
                "status": "FAILED",
                "key": key_name,
                "format": sig_format,
                "signer": signer_id,
                "error": response.text[:200],
            }
    except Exception as e:
        logger.error(f"   ❌ EXCEPTION: {str(e)}")
        return {"test": payment_number, "status": "EXCEPTION", "error": str(e)}


def main():
    logger.info("=" * 80)
    logger.info("LICK AUTHENTICATION TESTING - Multiple Key/Format Combinations")
    logger.info("=" * 80)

    tests = [
        (1, "LICK-KEY-BRYAN-MAIDEN", LICK_KEY_BRYAN_MAIDEN, "bryan-maiden", "hex"),
        (2, "LICK-KEY-BRYAN-MAIDEN", LICK_KEY_BRYAN_MAIDEN, "bryan-maiden", "base64"),
        (3, "KORE-LICK-HMAC-KEY", KORE_LICK_HMAC_KEY, "bryan-maiden", "hex"),
        (4, "KORE-LICK-HMAC-KEY", KORE_LICK_HMAC_KEY, "bryan-maiden", "base64"),
        (
            5,
            "LICK-KEY-BRYAN-MAIDEN",
            LICK_KEY_BRYAN_MAIDEN,
            "bryan@korenet.cloud",
            "hex",
        ),
        (
            6,
            "LICK-KEY-BRYAN-MAIDEN",
            LICK_KEY_BRYAN_MAIDEN,
            "bryan@korenet.cloud",
            "base64",
        ),
        (7, "KORE-LICK-HMAC-KEY", KORE_LICK_HMAC_KEY, "bryan@korenet.cloud", "hex"),
        (8, "KORE-LICK-HMAC-KEY", KORE_LICK_HMAC_KEY, "bryan@korenet.cloud", "base64"),
    ]

    results = []
    for test_num, key_name, key_value, signer_id, sig_format in tests:
        result = try_transfer(test_num, key_name, key_value, signer_id, sig_format)
        results.append(result)
        time.sleep(1)

    logger.info(f"\n{'='*80}")
    logger.info("TEST RESULTS SUMMARY")
    logger.info("=" * 80)

    successful = [r for r in results if r["status"] == "SUCCESS"]
    failed = [r for r in results if r.get("status", "") != "SUCCESS"]

    logger.info(f"✅ Successful: {len(successful)}/8")
    logger.info(f"❌ Failed: {len(failed)}/8")

    if successful:
        logger.info("\n✅ Working combinations:")
        for r in successful:
            logger.info(
                f"  Test {r['test']}: {r['key']} + {r['format']} + signer={r['signer']}"
            )

    if failed:
        logger.info("\n❌ Failed combinations:")
        for r in failed:
            logger.info(
                f"  Test {r['test']}: {r['key']} + {r['format']} + signer={r['signer']}"
            )

    with open("/home/ubuntu/repos/KoreNet/lick_test_results.json", "w") as f:
        json.dump(results, f, indent=2)

    logger.info(f"\n✅ Results saved to: lick_test_results.json")

    return results


if __name__ == "__main__":
    main()
