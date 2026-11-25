#!/usr/bin/env python3
"""
Execute All HSBC HK Transfers with ACK Functionality
Generates 3 transfer packs for 99M, 3B, and 16.9B USD amounts
"""

import hashlib
import hmac
import logging
import os
import subprocess
import sys
import time
from datetime import datetime

import requests

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("hsbc_hk_all_transfers_execution.log"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)


def execute_transfer_script(script_name, amount_description):
    """Execute a transfer script and return the result"""
    logger.info(f"🚀 Starting {amount_description} transfer execution...")

    try:
        result = subprocess.run(
            [sys.executable, script_name], capture_output=True, text=True, timeout=300
        )

        if result.returncode == 0:
            logger.info(f"✅ {amount_description} transfer completed successfully!")
            logger.info(f"Output: {result.stdout}")
            return True
        else:
            logger.error(f"❌ {amount_description} transfer failed!")
            logger.error(f"Error: {result.stderr}")
            return False

    except subprocess.TimeoutExpired:
        logger.error(f"⏰ {amount_description} transfer timed out after 5 minutes")
        return False
    except Exception as e:
        logger.error(
            f"💥 {amount_description} transfer failed with exception: {str(e)}"
        )
        return False


def generate_notarized_release_note(script_name, amount_description):
    """Generate notarized release note for a transfer"""
    logger.info(f"📄 Generating notarized release note for {amount_description}...")

    try:
        result = subprocess.run(
            [sys.executable, script_name], capture_output=True, text=True, timeout=60
        )

        if result.returncode == 0:
            logger.info(f"✅ {amount_description} notarized release note generated!")
            logger.info(f"Output: {result.stdout}")
            return True
        else:
            logger.error(f"❌ {amount_description} notarized release note failed!")
            logger.error(f"Error: {result.stderr}")
            return False

    except Exception as e:
        logger.error(f"💥 {amount_description} notarized release note failed: {str(e)}")
        return False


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
    """Execute all HSBC HK transfers with ACK functionality"""
    logger.info("🌟 STARTING ALL HSBC HK TRANSFERS WITH ACK FUNCTIONALITY")
    logger.info("=" * 80)

    start_time = datetime.now()

    transfers = [
        ("execute_99m_usd_pacs008_transfer_marjorie_investec.py", "99M USD"),
        ("execute_3b_usd_pacs008_transfer_marjorie_investec.py", "3B USD"),
        ("execute_16b_usd_pacs008_transfer_marjorie_investec.py", "16.9B USD"),
    ]

    notarized_notes = [
        ("generate_hsbc_hk_99m_notarized_release_note.py", "99M USD"),
        ("generate_hsbc_hk_3b_notarized_release_note.py", "3B USD"),
        ("generate_hsbc_hk_16b_notarized_release_note.py", "16.9B USD"),
    ]

    transfer_results = []
    notarized_results = []

    logger.info("📋 EXECUTING TRANSFERS:")
    for script, description in transfers:
        success = execute_transfer_script(script, description)
        transfer_results.append((description, success))
        time.sleep(2)

    logger.info("\n📋 GENERATING NOTARIZED RELEASE NOTES:")
    for script, description in notarized_notes:
        success = generate_notarized_release_note(script, description)
        notarized_results.append((description, success))
        time.sleep(1)

    end_time = datetime.now()
    execution_time = end_time - start_time

    logger.info("=" * 80)
    logger.info("📊 EXECUTION SUMMARY:")
    logger.info(f"⏱️  Total Execution Time: {execution_time}")

    logger.info("\n💰 TRANSFER RESULTS:")
    for description, success in transfer_results:
        status = "✅ SUCCESS" if success else "❌ FAILED"
        logger.info(f"   {description}: {status}")

    logger.info("\n📄 NOTARIZED RELEASE NOTE RESULTS:")
    for description, success in notarized_results:
        status = "✅ SUCCESS" if success else "❌ FAILED"
        logger.info(f"   {description}: {status}")

    total_transfers = len(transfer_results)
    successful_transfers = sum(1 for _, success in transfer_results if success)
    total_notes = len(notarized_results)
    successful_notes = sum(1 for _, success in notarized_results if success)

    logger.info(f"\n🎯 OVERALL RESULTS:")
    logger.info(f"   Transfers: {successful_transfers}/{total_transfers} successful")
    logger.info(f"   Notarized Notes: {successful_notes}/{total_notes} successful")

    if successful_transfers == total_transfers and successful_notes == total_notes:
        logger.info(
            "🎉 ALL HSBC HK TRANSFERS AND DOCUMENTATION COMPLETED SUCCESSFULLY!"
        )
        logger.info(
            "📦 Generated comprehensive PDFs with ACK confirmations and notarized release notes"
        )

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

        return True
    else:
        logger.error("⚠️  Some transfers or documentation generation failed")
        return False


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
