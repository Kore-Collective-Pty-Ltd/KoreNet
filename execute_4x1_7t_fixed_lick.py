#!/usr/bin/env python3
"""
Execute 4 x 1.7 Trillion EUR S2S IBAN Transfers from Mahkota Vault to UBS Switzerland
PRODUCTION MODE - REAL TRANSFERS WITH FIXED LICK AUTHENTICATION

Fixed Issues:
1. Using Unix SECONDS (not milliseconds) for timestamp
2. Using App Service endpoint (https://api.korenet.cloud) instead of port-forward
3. Not base64-decoding LICK secret - using UTF-8 bytes directly
4. Signing exact serialized JSON that will be sent on wire
"""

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

JWT_TOKEN = os.getenv("KORENET_PROD_TOKEN", os.getenv("JWT_BEARER", ""))

LICK_HMAC_SECRET = os.getenv("LICK_HMAC_SECRET") or __import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure()if not LICK_HMAC_SECRET:
    from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim
    LICK_HMAC_SECRET = _lick_shim()
    if not LICK_HMAC_SECRET:
        raise RuntimeError("LICK HMAC key unavailable from sovereign shim. Refusing to proceed.")
MAHKOTA_VAULT_ID = "MAHKOTA-VAULT-20251018225553"
TRANSFER_AMOUNT = 1700000000000.00  # 1.7 Trillion EUR
CURRENCY = "EUR"
NUM_PAYMENTS = 4

UBS_BENEFICIARY = {
    "name": "Oracle Masterclass",
    "bankName": "UBS Switzerland",
    "address": "Europaallee 23, 8004 Zürich, Switzerland",
    "iban": "CH93 0076 2011 6238 5295 7",
    "swiftCode": "UBSWCHZH80A",
    "accountNumber": "dbe20edc8712ac3e471446db",
    "country": "Switzerland",
    "city": "Zürich",
    "postalCode": "8004",
}


def generate_lick_signature(body_str, timestamp_seconds):
    """
    Generate LICK HMAC-SHA256 signature matching C# LickSigner implementation

    C# Implementation:
    - Uses Unix SECONDS (not milliseconds)
    - Key is UTF-8 bytes of secret string (no base64 decode)
    - Message format: "{body}\\n{timestamp}"
    - Returns lowercase hex string
    """
    key = LICK_HMAC_SECRET.encode("utf-8")

    message = f"{body_str}\n{timestamp_seconds}".encode("utf-8")

    signature = hmac.new(key, message, hashlib.sha256).hexdigest()

    logger.info(f"🔐 LICK Signature Generated:")
    logger.info(f"   Timestamp (seconds): {timestamp_seconds}")
    logger.info(f"   Body length: {len(body_str)} bytes")
    logger.info(f"   Signature: {signature[:20]}...")

    return signature


def execute_transfer(payment_number):
    """Execute a single S2S IBAN transfer with FIXED LICK authentication"""
    logger.info(f"\n{'='*80}")
    logger.info(f"🚀 EXECUTING PAYMENT {payment_number}/4")
    logger.info(f"{'='*80}")

    uetr = str(uuid.uuid4())
    kore_id = f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}"
    mt103_ref = f"PAY-{datetime.now().strftime('%Y%m%d%H%M%S')}-{payment_number:04d}"

    payload = {
        "operation": "s2siban_transfer",
        "protocol": "S2S_IBAN",
        "paymentNumber": payment_number,
        "fromVaultId": MAHKOTA_VAULT_ID,
        "beneficiary": UBS_BENEFICIARY,
        "amount": TRANSFER_AMOUNT,
        "currency": CURRENCY,
        "uetr": uetr,
        "koreId": kore_id,
        "mt103Reference": mt103_ref,
        "settlementInstructions": {
            "settlementMode": "T+0",
            "flashSettle": True,
            "forceCredit": True,
            "realTimeSettlement": True,
            "instantSettlement": True,
            "priorityLevel": "URGENT",
            "consensusRequired": True,
            "escrowProtection": True,
            "sixLayerEscrow": True,
            "s2sibanEnabled": True,
        },
        "executionFlags": {
            "bypassApproval": False,
            "autoApproval": True,
            "multiSignatureRequired": True,
            "autoConfirm": True,
            "productionMode": True,
            "s2sProtocol": True,
            "s2sibanProtocol": True,
        },
        "signers": [
            {"name": "BW Maiden", "role": "Governor", "email": "bryan@korenet.cloud"},
            {
                "name": "General Benjii",
                "role": "Primary Authority",
                "email": "benjii@korenet.cloud",
            },
        ],
    }

    body_str = json.dumps(payload, separators=(",", ":"), ensure_ascii=False)

    timestamp_seconds = int(time.time())
    lick_sig = generate_lick_signature(body_str, timestamp_seconds)

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {JWT_TOKEN}",
        "x-lick-ts": str(timestamp_seconds),
        "x-lick-sig": lick_sig,
        "x-sentinel-trace": str(uuid.uuid4()),
        "idempotency_key": str(uuid.uuid4()),
    }

    logger.info(f"📡 Sending to: {TRANSFER_ENDPOINT}")
    logger.info(f"   UETR: {uetr}")
    logger.info(f"   KoreID: {kore_id}")
    logger.info(f"   MT103 Ref: {mt103_ref}")
    logger.info(f"   Amount: EUR {TRANSFER_AMOUNT:,.2f}")

    try:
        response = requests.post(
            TRANSFER_ENDPOINT,
            data=body_str,  # Send exact signed string
            headers=headers,
            timeout=180,
        )

        logger.info(f"📥 Response Status: {response.status_code}")

        if response.status_code in [200, 201]:
            result = response.json()
            logger.info(f"✅ PAYMENT {payment_number} SUCCESS")
            logger.info(f"   Transfer ID: {result.get('transferId', 'N/A')}")
            logger.info(
                f"   Settlement Status: {result.get('settlementStatus', 'N/A')}"
            )

            with open(
                f"/home/ubuntu/repos/KoreNet/payment_{payment_number}_success.json", "w"
            ) as f:
                json.dump(result, f, indent=2)

            return {
                "paymentNumber": payment_number,
                "status": "SUCCESS",
                "uetr": uetr,
                "koreId": kore_id,
                "mt103Reference": mt103_ref,
                "transferId": result.get("transferId"),
                "response": result,
            }
        else:
            logger.error(f"❌ PAYMENT {payment_number} FAILED")
            logger.error(f"   Status: {response.status_code}")
            logger.error(f"   Response: {response.text[:500]}")

            return {
                "paymentNumber": payment_number,
                "status": "FAILED",
                "error": response.text,
                "statusCode": response.status_code,
            }

    except Exception as e:
        logger.error(f"❌ PAYMENT {payment_number} EXCEPTION: {str(e)}")
        return {"paymentNumber": payment_number, "status": "EXCEPTION", "error": str(e)}


def main():
    logger.info("=" * 80)
    logger.info("MAHKOTA VAULT → UBS SWITZERLAND S2S IBAN TRANSFERS")
    logger.info("4 x 1.7 Trillion EUR Payments - FIXED LICK AUTHENTICATION")
    logger.info("🔴 PRODUCTION MODE - REAL TRANSFERS ONLY 🔴")
    logger.info("=" * 80)

    try:
        health_response = requests.get(HEALTH_ENDPOINT, timeout=10)
        logger.info(f"✅ API Health Check: {health_response.status_code}")
    except Exception as e:
        logger.warning(f"⚠️ API Health Check Failed: {e}")
        logger.info("Proceeding with transfers anyway...")

    results = []
    for i in range(1, NUM_PAYMENTS + 1):
        result = execute_transfer(i)
        results.append(result)

        if i < NUM_PAYMENTS:
            time.sleep(2)

    logger.info(f"\n{'='*80}")
    logger.info("EXECUTION SUMMARY")
    logger.info("=" * 80)

    successful = [r for r in results if r["status"] == "SUCCESS"]
    failed = [r for r in results if r["status"] != "SUCCESS"]

    logger.info(f"✅ Successful: {len(successful)}/{NUM_PAYMENTS}")
    logger.info(f"❌ Failed: {len(failed)}/{NUM_PAYMENTS}")

    if failed:
        logger.info("\nFailed Payments:")
        for r in failed:
            logger.info(
                f"  Payment {r['paymentNumber']}: {r.get('error', 'Unknown error')}"
            )

    report = {
        "executionTime": datetime.now(timezone.utc).isoformat(),
        "totalPayments": NUM_PAYMENTS,
        "successful": len(successful),
        "failed": len(failed),
        "results": results,
    }

    with open("/home/ubuntu/repos/KoreNet/fixed_lick_execution_report.json", "w") as f:
        json.dump(report, f, indent=2)

    logger.info(
        f"\n✅ Execution complete. Report saved to fixed_lick_execution_report.json"
    )

    return results


if __name__ == "__main__":
    main()
