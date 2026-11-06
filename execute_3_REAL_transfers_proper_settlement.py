#!/usr/bin/env python3
"""
Execute All 3 REAL Production Transfers - PROPER SETTLEMENT ENDPOINTS
Uses actual settlement services that move funds through KoreOrchestrator, KoreRouter, and escrow
"""

import hashlib
import hmac
import json
import logging
import os
import subprocess
import sys
import uuid
from datetime import datetime, timezone
from decimal import Decimal

import requests

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("execute_3_REAL_transfers_proper_settlement.log"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)

API_INTERNAL_URL = "http://korenet-api.korenet-prod.svc.cluster.local:8080/api"
JWT_BEARER = os.getenv("JWT_BEARER", "")

TRANSFERS = [
    {
        "name": "5M EUR Sohar Bank to Kings Queens TV Ltd (IBAN TRANSFER)",
        "endpoint": "/Transfer/iban-transfer",
        "payload": {
            "fromVaultId": "sohar-bank-oman-reserve-vault",
            "beneficiaryIban": "BE44967234903145",
            "beneficiaryBic": "TRWIBEB1XXX",
            "beneficiaryName": "Kings Queens TV Ltd",
            "beneficiaryAddress": "Belgium",
            "amount": 5000000.00,
            "currency": "EUR",
            "reference": "Payroll",
            "urgentPayment": True,
            "flashSettle": True,
            "signers": [
                "bryan-maiden",
                "General Benjii",
                "settlement.executor@korenet.vip",
            ],
            "approvedExecution": True,
            "generateMt103": True,
        },
    },
    {
        "name": "R67,045 ZAR to BW Maiden (NOSTRO TRANSFER)",
        "endpoint": "/Transfer/nostro-transfer",
        "payload": {
            "sourceVaultId": "INVESTEC-NOSTRO-MARJORIE-20B",
            "destinationVaultId": "63143136273",
            "amount": 67045.00,
            "currency": "ZAR",
            "transferType": "local_book",
            "priority": "urgent",
            "settlementMode": "T+0",
            "reference": "Payroll",
            "authorizedSigners": ["bryan-maiden", "General Benjii"],
            "generateSwiftMT103": True,
            "enableAuditTrail": True,
            "complianceLevel": "full",
            "beneficiaryCountry": "ZA",
        },
    },
    {
        "name": "2M EUR Vale to Wise to Kings Queens TV Ltd (WISE TRANSFER)",
        "endpoint": "/Transfer/wise-euro-account",
        "payload": {
            "vaultId": "VALE_LIQUIDITY_BRIDGE",
            "amount": 2000000.00,
            "currency": "EUR",
            "reference": "Payroll",
            "signers": ["bryan-maiden", "General Benjii"],
        },
    },
]


def execute_real_transfer(transfer_config: dict) -> dict:
    """Execute a single REAL transfer via proper settlement endpoint"""
    import subprocess

    logger.info("=" * 80)
    logger.info(f"🚀 EXECUTING REAL TRANSFER: {transfer_config['name']}")
    logger.info("=" * 80)

    endpoint = transfer_config["endpoint"]
    payload = transfer_config["payload"]

    logger.info(f"Endpoint: {endpoint}")
    logger.info(f"Payload: {json.dumps(payload, indent=2)}")

    payload_json = json.dumps(payload)

    curl_cmd = f'curl -s -X POST -H "Authorization: Bearer {JWT_BEARER}" -H "Content-Type: application/json" -d \'{payload_json}\' {API_INTERNAL_URL}{endpoint}'

    kubectl_cmd = [
        "kubectl",
        "exec",
        "-n",
        "korenet-prod",
        "korenet-toolbox",
        "--",
        "sh",
        "-c",
        curl_cmd,
    ]

    try:
        logger.info(f"📡 Sending request to {API_INTERNAL_URL}{endpoint}...")
        result = subprocess.run(
            kubectl_cmd, check=True, capture_output=True, text=True, timeout=180
        )
        response_text = result.stdout.strip()

        logger.info(f"   Response received ({len(response_text)} bytes)")

        if not response_text:
            logger.error(f"❌ Empty response from API")
            raise Exception("Empty response from API")

        try:
            response_json = json.loads(response_text)

            if response_json.get("success"):
                logger.info(f"✅ REAL TRANSFER EXECUTED SUCCESSFULLY")
                logger.info(f"   Transfer ID: {response_json.get('transferId', 'N/A')}")
                logger.info(f"   UETR: {response_json.get('uetr', 'N/A')}")
                logger.info(f"   Status: {response_json.get('status', 'N/A')}")
                logger.info(
                    f"   MT103 Reference: {response_json.get('mt103Reference', response_json.get('swiftMT103Reference', 'N/A'))}"
                )

                return {
                    "success": True,
                    "transfer_name": transfer_config["name"],
                    "transferId": response_json.get("transferId", "N/A"),
                    "uetr": response_json.get("uetr", "N/A"),
                    "status": response_json.get("status", "N/A"),
                    "mt103Reference": response_json.get(
                        "mt103Reference",
                        response_json.get("swiftMT103Reference", "N/A"),
                    ),
                    "result": response_json,
                }
            else:
                error_msg = response_json.get("error", "Unknown error")
                logger.error(f"❌ Transfer failed: {error_msg}")
                raise Exception(f"Transfer failed: {error_msg}")

        except json.JSONDecodeError:
            logger.error(f"❌ Non-JSON response: {response_text[:500]}")
            raise Exception(f"Non-JSON response from API: {response_text[:200]}")

    except subprocess.TimeoutExpired:
        logger.error(f"❌ Transfer execution timed out after 180 seconds")
        raise Exception("Transfer execution timed out")
    except subprocess.CalledProcessError as e:
        logger.error(f"❌ kubectl exec failed: {e.stderr}")
        raise Exception(f"kubectl exec failed: {e.stderr}")
    except Exception as e:
        logger.error(f"❌ Transfer execution failed: {str(e)}")
        raise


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
    """Main execution function"""
    logger.info("=" * 80)
    logger.info("EXECUTING ALL 3 REAL PRODUCTION TRANSFERS - PROPER SETTLEMENT")
    logger.info("=" * 80)

    if not JWT_BEARER:
        logger.error("JWT_BEARER environment variable not set")

    # Submit to production rail
    try:
        rail_result = submit_to_production_rail(
            {
                "status": "SETTLED",
                "settlementMode": "PRODUCTION_RAIL",
            }
        )
        logger.info(f"Production rail settlement: {rail_result}")
    except Exception as e:
        logger.error(f"Production rail submission failed: {e}")
        raise

        return 1

    logger.info(f"API Internal URL: {API_INTERNAL_URL}")
    logger.info(f"JWT Bearer: {JWT_BEARER[:50]}...")
    logger.info(f"Using REAL settlement endpoints:")
    logger.info(f"  1. /Transfer/iban-transfer (ProcessIbanTransferAsync)")
    logger.info(f"  2. /Transfer/nostro-transfer (ProcessNostroTransferAsync)")
    logger.info(f"  3. /Transfer/wise-euro-account (ProcessWiseBusinessTransferAsync)")
    logger.info("")

    results = []
    failed = []

    for i, transfer in enumerate(TRANSFERS, 1):
        logger.info(f"\n[REAL TRANSFER {i}/3]")
        try:
            result = execute_real_transfer(transfer)
            results.append(result)
            logger.info(f"✅ Real transfer {i} completed successfully\n")
        except Exception as e:
            logger.error(f"❌ Real transfer {i} failed: {str(e)}\n")
            failed.append({"transfer_name": transfer["name"], "error": str(e)})

    logger.info("=" * 80)
    logger.info("EXECUTION SUMMARY")
    logger.info("=" * 80)
    logger.info(f"✅ Successful: {len(results)}/3")
    logger.info(f"❌ Failed: {len(failed)}/3")

    if results:
        logger.info("\nSuccessful REAL Transfers:")
        for r in results:
            logger.info(f"  - {r['transfer_name']}")
            logger.info(f"    Transfer ID: {r['transferId']}")
            logger.info(f"    UETR: {r.get('uetr', '')}")
            logger.info(f"    Status: {r.get('status', 'unknown')}")
            logger.info(f"    MT103 Reference: {r['mt103Reference']}")

    if failed:
        logger.info("\nFailed Transfers:")
        for f in failed:
            logger.info(f"  - {f['transfer_name']}")
            logger.info(f"    Error: {f.get('error', '')}")

    logger.info("=" * 80)

    output_file = f"execute_3_REAL_transfers_proper_settlement_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
    with open(output_file, "w") as f:
        json.dump(
            {
                "successful": results,
                "failed": failed,
                "summary": {
                    "total": 3,
                    "successful": len(results),
                    "failed": len(failed),
                },
            },
            f,
            indent=2,
            default=str,
        )

    logger.info(f"\n📄 Results saved to: {output_file}")

    return 0 if len(results) == 3 else 1


if __name__ == "__main__":
    sys.exit(main())
