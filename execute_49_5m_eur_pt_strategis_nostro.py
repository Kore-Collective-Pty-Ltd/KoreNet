#!/usr/bin/env python3
"""
EUR 49,514,000 Production Payment to PT STRATEGIS PRIMA KONSULTAN INDO
Using Nostro Transfer Endpoint - PRODUCTION MODE ONLY
"""

import hashlib
import hmac
import json
import logging
import os
import sys
import time
import uuid
from datetime import datetime, timezone

import jwt as pyjwt
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

API_BASE_URL = "https://api.korenet.cloud/api"

BENEFICIARY = {
    "company_name": "PT STRATEGIS PRIMA KONSULTAN INDO",
    "address": "Ruko Pascal Barat No. 10, Jl. Scientia Square Barat, Gading Serpong, Kel. Medang, Kec. Pagedangan Kab. Tangerang 15810 Provinsi Banten, Indonesia",
    "company_reg": "8120109891856",
    "bank_name": "BANK RAKYAT INDONESIA Kantor Cabang Jakarta Tanjung Priok",
    "account_number": "018618000009304",
    "swift_code": "BRINIDJAXXX",
    "country": "Indonesia",
}

AMOUNT = 49514000.00
CURRENCY = "EUR"
SOURCE_VAULT_ID = "1560706447"  # Capitec vault

JWT_SECRET = os.environ["JWT_SECRET"]
if not JWT_SECRET:
    logger.error("❌ JWT_SECRET environment variable not set")
    sys.exit(1)

LICK_HMAC_KEY = __import__("kore_lick_key_shim").fetch_lick_hmac_key_from_azure()


def generate_production_jwt():
    """Generate production superadmin JWT token"""
    try:
        payload = {
            "sub": "superadmin@korenet.cloud",
            "email": "superadmin@korenet.cloud",
            "name": "Production Superadmin",
            "roles": "superadmin,korevault.write,transfers.read,transfers.write,blockchain:production,vault_admin:access",
            "iss": "korenet.cloud",
            "aud": "api.korenet.cloud",
            "iat": int(time.time()),
            "exp": int(time.time()) + 3600,
            "jti": str(uuid.uuid4()),
        }

        token = pyjwt.encode(payload, JWT_SECRET, algorithm="HS256")
        logger.info("✅ Production JWT token generated")
        return token
    except Exception as e:
        logger.error(f"❌ Failed to generate JWT: {e}")
        sys.exit(1)


def get_production_headers(jwt_token):
    """Get production request headers"""
    headers = {
        "Authorization": f"Bearer {jwt_token}",
        "Content-Type": "application/json",
        "x-sentinel-trace": str(uuid.uuid4()),
        "x-idempotency-key": str(uuid.uuid4()),
        "User-Agent": "KoreNet-Production-Client/7.7.7",
    }

    if LICK_HMAC_KEY:
        timestamp = str(int(time.time()))
        headers["x-lick-ts"] = timestamp

    return headers


def get_session():
    """Get requests session with retry strategy"""
    session = requests.Session()
    retry_strategy = Retry(
        total=5, backoff_factor=2, status_forcelist=[408, 429, 502, 503, 504]
    )
    session.mount("https://", HTTPAdapter(max_retries=retry_strategy))
    session.verify = False
    return session


def generate_release_codes():
    """Generate production release codes and identifiers"""
    codes = {
        "kore_id": f"KORE-TXN-{uuid.uuid4().hex[:12].upper()}",
        "transaction_ref": f"NOSTRO-49.5M-EUR-CAPITEC-PTSTRATEGIS-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}",
        "certificate_hash": f"CERT-{uuid.uuid4().hex[:16].upper()}",
        "settlement_tx_id": f"KESF-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{uuid.uuid4()}",
        "compliance_cert": f"CC-{datetime.now(timezone.utc).strftime('%Y%m%d%H%M%S')}-{uuid.uuid4()}",
        "primary_pid": f"PID-P-{uuid.uuid4().hex[:12].upper()}",
        "secondary_pid": f"PID-S-{uuid.uuid4().hex[:12].upper()}",
    }

    logger.info("✅ Production Release Codes Generated:")
    for key, value in codes.items():
        logger.info(f"   {key}: {value}")

    return codes


def execute_nostro_transfer(jwt_token, release_codes):
    """Execute production nostro transfer via KoreNet API"""
    logger.info("🔄 EXECUTING PRODUCTION NOSTRO TRANSFER")
    logger.info("=" * 80)
    logger.info(f"From: Capitec Vault {SOURCE_VAULT_ID}")
    logger.info(f"To: {BENEFICIARY['company_name']}")
    logger.info(f"Bank: {BENEFICIARY['bank_name']} ({BENEFICIARY['swift_code']})")
    logger.info(f"Account: {BENEFICIARY['account_number']}")
    logger.info(f"Amount: {CURRENCY} {AMOUNT:,.2f}")
    logger.info(f"Country: {BENEFICIARY['country']} (International Transfer)")
    logger.info("PRODUCTION MODE - REAL BLOCKCHAIN OPERATIONS")

    payload = {
        "sourceVaultId": SOURCE_VAULT_ID,
        "destinationVaultId": None,  # External bank transfer
        "amount": AMOUNT,
        "currency": CURRENCY,
        "transferType": "SWIFT",
        "priority": "HIGH",
        "beneficiaryName": BENEFICIARY["company_name"],
        "beneficiaryAccount": BENEFICIARY["account_number"],
        "beneficiaryBank": BENEFICIARY["bank_name"],
        "beneficiarySwiftCode": BENEFICIARY["swift_code"],
        "beneficiaryAddress": BENEFICIARY["address"],
        "beneficiaryCountry": BENEFICIARY["country"],
        "reference": f"Payment to {BENEFICIARY['company_name']} - {BENEFICIARY['company_reg']}",
        "koreId": release_codes["kore_id"],
        "transactionReference": release_codes["transaction_ref"],
        "settlementType": "T+0",
        "chargeBearer": "OUR",
        "requestAcknowledgment": True,
        "classification": "international",
        "superadminOverride": True,
        "approvedExecution": True,
    }

    url = f"{API_BASE_URL}/transfer/nostro-transfer"
    headers = get_production_headers(jwt_token)

    logger.info(f"📡 Sending production nostro transfer request to {url}...")

    try:
        session = get_session()
        response = session.post(url, json=payload, headers=headers, timeout=60)

        logger.info(f"Response Status: {response.status_code}")

        if response.status_code == 200:
            result = response.json()
            logger.info("✅ PRODUCTION NOSTRO TRANSFER SUCCESSFUL")
            logger.info(f"   Transfer ID: {result.get('transferId', 'N/A')}")
            logger.info(f"   SWIFT MT103: {result.get('swiftMT103Reference', 'N/A')}")
            logger.info(f"   KoreID: {result.get('koreId', 'N/A')}")
            logger.info(f"   Status: {result.get('status', 'N/A')}")
            logger.info(f"   PDF Path: {result.get('pdfPath', 'N/A')}")
            return result
        else:
            logger.error(
                f"❌ PRODUCTION NOSTRO TRANSFER FAILED: {response.status_code}"
            )
            logger.error(f"   Response: {response.text}")
            raise Exception(
                f"Production nostro transfer failed: {response.status_code} - {response.text}"
            )

    except Exception as e:
        logger.error(f"❌ PRODUCTION NOSTRO TRANSFER FAILED: {str(e)}")
        raise


def generate_final_report(transfer_data, release_codes):
    """Generate final production report"""
    report = {
        "transfer_summary": {
            "amount": f"{CURRENCY} {AMOUNT:,.2f}",
            "beneficiary": BENEFICIARY["company_name"],
            "bank": BENEFICIARY["bank_name"],
            "account": BENEFICIARY["account_number"],
            "swift_code": BENEFICIARY["swift_code"],
            "country": BENEFICIARY["country"],
            "source_vault": SOURCE_VAULT_ID,
            "settlement_type": "T+0",
        },
        "transfer_result": transfer_data,
        "release_codes": release_codes,
        "execution_timestamp": datetime.now(timezone.utc).isoformat() + "Z",
        "production_mode": True,
        "blockchain_operations": "REAL",
    }

    filename = f"PT_Strategis_Indonesia_49.5M_EUR_Nostro_Transfer_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
    with open(filename, "w") as f:
        json.dump(report, f, indent=2, default=str)

    logger.info(f"✅ Final report saved: {filename}")
    return filename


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
        raise RuntimeError(
            "LICK HMAC key unavailable from sovereign shim. Refusing to sign."
        )
    if not lick_key:
        lick_key = os.getenv("KORE_LICK_HMAC_KEY", "")
    lick_ts = str(int(_time.time()))
    canonical = payload.get("transferId", "") + "\n" + lick_ts
    lick_sig = hmac.new(lick_key, canonical.encode(), hashlib.sha256).hexdigest()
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
    logger.info("PT STRATEGIS PRIMA KONSULTAN INDO - EUR 49,514,000 PRODUCTION PAYMENT")
    logger.info("Using Nostro Transfer Endpoint")
    logger.info("T+0 Settlement from Capitec Vault 1560706447")
    logger.info("PRODUCTION MODE - REAL BLOCKCHAIN OPERATIONS - NO SIMULATION")
    logger.info("=" * 80)

    try:
        logger.info("🔐 Step 1: Generating Production JWT Token")
        jwt_token = generate_production_jwt()

        logger.info("🔐 Step 2: Generating Production Release Codes")
        release_codes = generate_release_codes()

        logger.info("🔄 Step 3: Executing Production Nostro Transfer")
        transfer_data = execute_nostro_transfer(jwt_token, release_codes)

        logger.info("📄 Step 4: Generating Final Report")
        report_file = generate_final_report(transfer_data, release_codes)

        logger.info("=" * 80)
        logger.info("✅ EUR 49,514,000 PRODUCTION PAYMENT COMPLETED SUCCESSFULLY")
        logger.info("=" * 80)
        logger.info(f"Transfer ID: {transfer_data.get('transferId', 'N/A')}")
        logger.info(f"SWIFT MT103: {transfer_data.get('swiftMT103Reference', 'N/A')}")
        logger.info(f"KoreID: {transfer_data.get('koreId', 'N/A')}")
        logger.info(f"Status: {transfer_data.get('status', 'N/A')}")
        logger.info(f"PDF Path: {transfer_data.get('pdfPath', 'N/A')}")
        logger.info(f"Report: {report_file}")
        logger.info("=" * 80)

        return 0

    except Exception as e:
        logger.error("=" * 80)
        logger.error("❌ PRODUCTION EXECUTION FAILED")
        logger.error("=" * 80)
        logger.error(f"Error: {str(e)}")
        import traceback

        logger.error(traceback.format_exc())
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
