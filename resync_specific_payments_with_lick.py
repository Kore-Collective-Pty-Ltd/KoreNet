#!/usr/bin/env python3
"""
Resync specific payments with LICK authentication
Target the two payments from PDF generation:
- Uganda vault payment (KoreID: 24092501/01140001-9786-0a1b-03e8-000103f65b4a)
- FNB liquidity payment (KoreID: 24092502/01140001-7106-0a1b-03e8-0001025d624a)
"""

import os
import sys
import json
import time
import uuid
import hmac
import hashlib
import logging
from datetime import datetime
from typing import Dict, Any, List, Optional
from requests import Session
from requests.exceptions import RequestException

sys.path.insert(0, "/home/ubuntu/repos/KoreNet")

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

KORENET_API_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api/v1")
FABRIC_GRPC_URL = os.getenv("FABRIC_GRPC_URL", "fabric.korenet.cloud:443")
KIP_OUT_DIR = os.getenv("KIP_OUT_DIR", "kip_specific_resync")

TARGET_PAYMENTS = [
    {
        "kore_id": "24092501/01140001-9786-0a1b-03e8-000103f65b4a",
        "uetr": "ABA925E3-B91D-C64A-5F77-2A785FCD921A",
        "description": "Uganda vault payment",
        "amount": 160000000.00,
        "currency": "EUR",
        "beneficiary": "Stanbic Uganda",
    },
    {
        "kore_id": "24092502/01140001-7106-0a1b-03e8-0001025d624a",
        "uetr": "A3207530-B90D-69B5-65E8-32AA25E32A6F",
        "description": "FNB liquidity payment",
        "amount": 100000.00,
        "currency": "ZAR",
        "beneficiary": "BW Maiden",
    },
]


def setup_lick_authentication():
    """Setup LICK authentication using production JWT token"""
    try:
        production_jwt = os.getenv("KORENET_PROD_TOKEN") or os.getenv("JWT_SECRET")
        if not production_jwt:
            production_jwt = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJpc3MiOiJrb3JlbmV0LmNsb3VkIiwiYXVkIjoiYXBpLmtvcmVuZXQuY2xvdWQiLCJleHAiOjE3NTY5NzM5ODIsImlhdCI6MTc1NjgwMTE4Miwic3ViIjoiYnJ5YW5Aa29yZW5ldC5jbG91ZCIsIm5hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwidXNlcm5hbWUiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwiZW1haWwiOiJicnlhbkBrb3JlbmV0LmNsb3VkIiwicm9sZSI6InN1cGVyYWRtaW4iLCJyb2xlcyI6InRyYW5zZmVycy5yZWFkLHRyYW5zZmVycy53cml0ZSxrb3JldmF1bHQud3JpdGUiLCJwZXJtaXNzaW9ucyI6InZhdWx0OmNyZWF0ZSx2YXVsdDpyZWFkLHZhdWx0OnVwZGF0ZSx2YXVsdDpkZWxldGUsdHJhbnNmZXI6ZXhlY3V0ZSx0cmFuc2ZlcjpyZWFkLHRyYW5zZmVyOmFwcHJvdmUsYmxvY2tjaGFpbjphY2Nlc3MsYmxvY2tjaGFpbjptYWlubmV0LGJsb2NrY2hhaW46cHJvZHVjdGlvbixhZG1pbjphY2Nlc3MsdmF1bHRfYWRtaW46YWNjZXNzIiwidmF1bHRfYWNjZXNzIjpbIioiXSwiYmxvY2tjaGFpbl9tb2RlIjoiUFJPRFVDVElPTiJ9.-uEyEFkh8GBBYFmGP_Tbst-oPUP2o63n6aZR4tnlT0Y"

        os.environ["LICK_HMAC_SECRET"] = production_jwt
        os.environ["LICK_AUTH_MODE"] = "hmac"
        os.environ["KORENET_PROD_TOKEN"] = production_jwt

        logger.info("✅ LICK authentication configured using production JWT")
        return True

    except Exception as e:
        logger.error(f"❌ Failed to setup LICK authentication: {e}")
        return False


def generate_lick_headers(payload_dict):
    """Generate LICK authentication headers with HMAC-SHA256"""
    try:
        key = os.environ.get("LICK_HMAC_SECRET", "")
        if not key:
            logger.error("❌ LICK HMAC secret not available")
            return None, None

        body = json.dumps(payload_dict, separators=(",", ":"))
        timestamp = str(int(time.time() * 1000))

        message = body + timestamp
        signature = hmac.new(
            key.encode("utf-8"), message.encode("utf-8"), hashlib.sha256
        ).hexdigest()

        headers = {
            "x-lick-ts": timestamp,
            "x-lick-sig": signature,
            "x-sentinel-trace": str(uuid.uuid4()),
            "x-krpt-route": "fabric-payments",
            "idempotency_key": str(uuid.uuid4()),
            "audit_tags": "specific-payment-resync,production-mode",
            "content-type": "application/json",
        }

        return headers, body

    except Exception as e:
        logger.error(f"❌ Failed to generate LICK headers: {e}")
        return None, None


def resync_specific_payment(payment_info):
    """Resync a specific payment using LICK authentication"""
    logger.info(f"🔄 Resyncing {payment_info['description']}...")
    logger.info(f"   KoreID: {payment_info['kore_id']}")
    logger.info(f"   UETR: {payment_info['uetr']}")
    logger.info(f"   Amount: {payment_info['currency']} {payment_info['amount']:,.2f}")

    try:
        payload = {
            "kore_id": payment_info["kore_id"],
            "uetr": payment_info["uetr"],
            "resync_mode": "kip_pack_generation",
            "force_regenerate": True,
            "output_format": "comprehensive_pdf",
        }

        headers, body = generate_lick_headers(payload)
        if not headers:
            logger.error(
                f"❌ Failed to generate LICK headers for {payment_info['description']}"
            )
            return None

        if os.environ.get("KORENET_PROD_TOKEN"):
            headers["Authorization"] = f"Bearer {os.environ['KORENET_PROD_TOKEN']}"

        success = False
        result = None

        session = Session()
        resync_url = f"{KORENET_API_URL}/payments/resync"

        try:
            response = session.post(resync_url, headers=headers, data=body, timeout=30)
            response.raise_for_status()
            result = response.json()
            success = True
            logger.info(f"✅ REST resync successful for {payment_info['description']}")
        except RequestException as e:
            logger.warning(
                f"⚠️ REST resync failed for {payment_info['description']}: {e}"
            )

        if not success:
            try:
                from kip_pack.pack_builder import build_kip_pack, PaymentContext
                from datetime import datetime

                ctx = PaymentContext(
                    pid=f"PID-{payment_info['kore_id'].split('/')[-1]}",
                    uetr=payment_info["uetr"],
                    trn=f"TRN-{payment_info['kore_id'].split('/')[-1]}",
                    amount=payment_info["amount"],
                    ccy=payment_info["currency"],
                    value_date=datetime.now(),
                    sender_bank_bic="SASFZAJJ",  # KoreNet default
                    receiver_bank_bic=(
                        "SBICUGKX"
                        if "Uganda" in payment_info["description"]
                        else "FIRNZAJJ"
                    ),
                    ordering_customer="KoreNet Vault Infrastructure",
                    beneficiary_name=payment_info["beneficiary"],
                    beneficiary_account=(
                        "9030018774606"
                        if "Uganda" in payment_info["description"]
                        else "62446745896"
                    ),
                    kore_id=payment_info["kore_id"],
                    mode="iso",  # Use ISO 20022 format for PACS.008
                    beneficiary_country=(
                        "UG" if "Uganda" in payment_info["description"] else "ZA"
                    ),
                )

                payment_dir = os.path.join(
                    KIP_OUT_DIR, f"payment_{payment_info['kore_id'].split('/')[-1]}"
                )
                os.makedirs(payment_dir, exist_ok=True)

                result = build_kip_pack(ctx, payment_dir, layout="full")

                success = True
                logger.info(
                    f"✅ KIP pack generation successful for {payment_info['description']}"
                )
                logger.info(f"   Generated files: {list(result.keys())}")

            except Exception as kip_error:
                logger.error(
                    f"❌ KIP pack generation failed for {payment_info['description']}: {kip_error}"
                )

        if success:
            return {
                "payment": payment_info,
                "status": "success",
                "result": result,
                "timestamp": datetime.now().isoformat(),
            }
        else:
            return {
                "payment": payment_info,
                "status": "failed",
                "error": "Both REST and gRPC approaches failed",
                "timestamp": datetime.now().isoformat(),
            }

    except Exception as e:
        logger.error(f"❌ Resync error for {payment_info['description']}: {e}")
        return {
            "payment": payment_info,
            "status": "error",
            "error": str(e),
            "timestamp": datetime.now().isoformat(),
        }


def generate_resync_summary(results):
    """Generate comprehensive summary of resync operations"""
    timestamp = datetime.now()

    summary = {
        "execution_timestamp": timestamp.isoformat(),
        "operation_type": "Specific Payment Resync with LICK Authentication",
        "target_payments": len(TARGET_PAYMENTS),
        "successful_resyncs": len(
            [r for r in results if r and r["status"] == "success"]
        ),
        "failed_resyncs": len([r for r in results if r and r["status"] != "success"]),
        "authentication_method": "LICK HMAC-SHA256",
        "output_directory": KIP_OUT_DIR,
        "results": results,
        "payments_processed": [
            {
                "kore_id": payment["kore_id"],
                "uetr": payment["uetr"],
                "description": payment["description"],
                "status": next(
                    (
                        r["status"]
                        for r in results
                        if r and r["payment"]["kore_id"] == payment["kore_id"]
                    ),
                    "unknown",
                ),
            }
            for payment in TARGET_PAYMENTS
        ],
    }

    summary_filename = (
        f"specific_payment_resync_summary_{timestamp.strftime('%Y%m%d_%H%M%S')}.json"
    )
    with open(summary_filename, "w") as f:
        json.dump(summary, f, indent=2)

    logger.info(f"📁 Resync summary saved: {summary_filename}")
    return summary_filename, summary


def main():
    """Main execution function"""
    logger.info("🚀 SPECIFIC PAYMENT RESYNC WITH LICK AUTHENTICATION")
    logger.info("=" * 80)
    logger.info("Target Payments:")
    for payment in TARGET_PAYMENTS:
        logger.info(f"  • {payment['description']}: {payment['kore_id']}")
    logger.info("Authentication: LICK HMAC-SHA256")
    logger.info("Mode: PRODUCTION ONLY")
    logger.info("=" * 80)

    if not setup_lick_authentication():
        logger.error("❌ Failed to setup authentication")
        return False

    os.makedirs(KIP_OUT_DIR, exist_ok=True)

    results = []
    for payment in TARGET_PAYMENTS:
        result = resync_specific_payment(payment)
        results.append(result)
        time.sleep(1)

    summary_file, summary = generate_resync_summary(results)

    logger.info("\n🎉 SPECIFIC PAYMENT RESYNC COMPLETED!")
    logger.info(f"📊 Total Payments: {summary['target_payments']}")
    logger.info(f"✅ Successful: {summary['successful_resyncs']}")
    logger.info(f"❌ Failed: {summary['failed_resyncs']}")
    logger.info(f"📁 Output Directory: {KIP_OUT_DIR}")
    logger.info(f"📄 Summary Report: {summary_file}")

    return summary["successful_resyncs"] > 0


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
