#!/usr/bin/env python3
"""
Execute R2.5M ZAR Payment to Dr Li Strydom at ABSA
Using Universal LICK Authentication (Fixed Format) with SARB SAMOS Settlement

Payment Details:
- Amount: R2,500,000.00 ZAR
- Source: INVESTEC-NOSTRO-MARJORIE-20B (Treasury Nostro for SARB Settlement)
- Beneficiary: Dr Li Strydom
- Account: 4051895797
- Bank: ABSA Bank
- Branch Code: 632005
- SWIFT: ABSAZAJJ
- Settlement: T+0 Universal Flash via SARB SAMOS → ABSA
- Authentication: Universal LICK (payload|timestamp|nonce|signerId) + JWT Bearer
"""

import base64
import hashlib
import hmac
import json
import logging
import os
import sys
import time
import uuid
from datetime import datetime, timezone
from typing import Any, Dict

import requests

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("2.5m_zar_dr_li_strydom_universal_lick_fixed.log"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)

# Configuration
KORENET_API_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
KORENET_PROD_TOKEN = os.getenv("KORENET_PROD_TOKEN", os.getenv("JWT_BEARER", ""))
LICK_HMAC_KEY = os.getenv(
    "KORE_LICK_HMAC_KEY", os.getenv("JWT_SECRET", "korenet-production-hmac-key")
) or os.getenv("LICK_HMAC_SECRET")
if not LICK_HMAC_KEY:
    LICK_HMAC_KEY = os.getenv("JWT_SECRET", "korenet-production-hmac-key")

PAYMENT_CONFIG = {
    "amount": 2500000.00,
    "currency": "ZAR",
    "source_vault": "INVESTEC-NOSTRO-MARJORIE-20B",
    "beneficiary": {
        "name": "Dr Li Strydom",
        "account_number": "4051895797",
        "bank": "ABSA Bank",
        "swift_bic": "ABSAZAJJ",
        "branch_code": "632005",
        "account_type": "Cheque Account",
        "country": "ZA",
    },
    "settlement": {
        "type": "T+0",
        "mode": "UNIVERSAL_FLASH",
        "route": "sarb-samos->absa",
        "flash_settle": True,
        "anchoring": True,
    },
    "signers": ["bryan-maiden", "general-benjii"],
    "approved_execution": True,
    "dry_run": False,
}


def generate_kore_id() -> str:
    """Generate KoreID for transaction"""
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d")
    unique_id = str(uuid.uuid4())[:8].upper()
    return f"KORE-TXN-{timestamp}-{unique_id}"


def mask_account_number(account_number: str) -> str:
    """Mask account number showing only last 4 digits for logging"""
    if not account_number or len(account_number) <= 4:
        return "****"
    return "*" * (len(account_number) - 4) + account_number[-4:]


def to_camel_case(snake_str: str) -> str:
    """Convert snake_case to camelCase"""
    components = snake_str.split("_")
    return components[0] + "".join(x.title() for x in components[1:])


def dict_to_camel_case(data):
    """Recursively convert dict keys to camelCase"""
    if isinstance(data, dict):
        return {to_camel_case(k): dict_to_camel_case(v) for k, v in data.items()}
    elif isinstance(data, list):
        return [dict_to_camel_case(item) for item in data]
    else:
        return data


def canonicalize_json(payload_dict: Dict[str, Any]) -> str:
    """Canonicalize JSON to match System.Text.Json (camelCase, compact)"""
    camel_case_dict = dict_to_camel_case(payload_dict)
    return json.dumps(camel_case_dict, separators=(",", ":"), ensure_ascii=True)


def generate_universal_lick_signature(
    payload_str: str, timestamp_seconds: int, nonce: str, signer_id: str
) -> str:
    """
    Generate Universal LICK signature per LickKeyService.cs:
    signaturePayload = payload|timestamp|nonce|signerId
    Returns base64-encoded HMAC-SHA256

    Args:
        payload_str: Canonical JSON string
        timestamp_seconds: Unix timestamp in seconds (not milliseconds)
        nonce: UUID nonce
        signer_id: Signer identifier (e.g., "bryan-maiden")

    Returns:
        Base64-encoded HMAC-SHA256 signature
    """
    hmac_key = base64.b64decode(LICK_HMAC_KEY)

    signature_payload = f"{payload_str}|{timestamp_seconds}|{nonce}|{signer_id}"

    hmac_bytes = hmac.new(
        hmac_key, signature_payload.encode("utf-8"), hashlib.sha256
    ).digest()

    signature = base64.b64encode(hmac_bytes).decode("utf-8")

    logger.info(f"🔐 Universal LICK Signature Generated:")
    logger.info(f"   Timestamp: {timestamp_seconds} (seconds)")
    logger.info(f"   Nonce: {nonce}")
    logger.info(f"   Signer: {signer_id}")
    logger.info(f"   Payload length: {len(payload_str)} bytes")
    logger.info(f"   Signature (base64): {signature[:30]}...")

    return signature


def execute_treasury_transfer_with_universal_lick(kore_id: str) -> Dict[str, Any]:
    """
    Execute R2.5M ZAR treasury transfer using Universal LICK authentication
    """
    logger.info("=" * 80)
    logger.info("EXECUTING R2.5M ZAR TREASURY TRANSFER")
    logger.info("Universal LICK Authentication + JWT Bearer")
    logger.info("=" * 80)

    logger.info(f"🎯 Transaction Details:")
    logger.info(f"   KoreID: {kore_id}")
    logger.info(
        f"   Amount: R{PAYMENT_CONFIG['amount']:,.2f} {PAYMENT_CONFIG['currency']}"
    )
    logger.info(f"   Source Vault: {PAYMENT_CONFIG['source_vault']}")
    logger.info(f"   Beneficiary: {PAYMENT_CONFIG['beneficiary']['name']}")
    logger.info(
        f"   Account: {mask_account_number(PAYMENT_CONFIG['beneficiary']['account_number'])}"
    )
    logger.info(
        f"   Bank: {PAYMENT_CONFIG['beneficiary']['bank']} ({PAYMENT_CONFIG['beneficiary']['swift_bic']})"
    )
    logger.info(f"   Branch: {PAYMENT_CONFIG['beneficiary']['branch_code']}")
    logger.info(f"   Settlement Route: {PAYMENT_CONFIG['settlement']['route']}")
    logger.info(
        f"   Settlement Type: {PAYMENT_CONFIG['settlement']['type']} {PAYMENT_CONFIG['settlement']['mode']}"
    )
    logger.info(f"   Priority: URGENT")

    payload = {
        "from_vault_id": PAYMENT_CONFIG["source_vault"],
        "to_recipient_code": "ABSA-ZA",
        "account_holder": PAYMENT_CONFIG["beneficiary"]["name"],
        "account_number": PAYMENT_CONFIG["beneficiary"]["account_number"],
        "swift_bic": PAYMENT_CONFIG["beneficiary"]["swift_bic"],
        "bank_name": PAYMENT_CONFIG["beneficiary"]["bank"],
        "currency": PAYMENT_CONFIG["currency"],
        "amount": PAYMENT_CONFIG["amount"],
        "reference": f"R2.5M ZAR Payment - {PAYMENT_CONFIG['beneficiary']['name']} ABSA Account",
        "flash_settle": PAYMENT_CONFIG["settlement"]["flash_settle"],
        "anchoring": PAYMENT_CONFIG["settlement"]["anchoring"],
        "source_bridge": "investec-nostro",
        "payout_route": PAYMENT_CONFIG["settlement"]["route"],
        "signers": PAYMENT_CONFIG["signers"],
        "approved_execution": PAYMENT_CONFIG["approved_execution"],
        "dry_run": PAYMENT_CONFIG["dry_run"],
        "transfer_type": "NOSTRO_BANK_TRANSFER",
        "kore_id": kore_id,
    }

    canonical_json = canonicalize_json(payload)

    timestamp_seconds = int(time.time())  # SECONDS, not milliseconds
    nonce = str(uuid.uuid4())
    signer_id = "bryan-maiden"

    lick_signature = generate_universal_lick_signature(
        canonical_json, timestamp_seconds, nonce, signer_id
    )

    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {KORENET_PROD_TOKEN}",
        "x-lick-ts": str(timestamp_seconds),  # Seconds as string
        "x-lick-sig": lick_signature,  # Base64 signature
        "x-lick-nonce": nonce,  # UUID nonce
        "x-lick-signer": signer_id,  # Signer ID
        "x-sentinel-trace": str(uuid.uuid4()),
        "x-krpt-route": "sarb-samos",
        "Idempotency-Key": str(uuid.uuid4()),
        "audit_tags": "org=KORE,env=prod,team=treasury,transfer=nostro",
    }

    logger.info("\n🔐 Dual Authentication:")
    logger.info(f"   JWT Bearer: {KORENET_PROD_TOKEN[:50]}...")
    logger.info(f"   LICK Timestamp: {timestamp_seconds} (seconds)")
    logger.info(f"   LICK Signature: {lick_signature[:32]}...")
    logger.info(f"   LICK Nonce: {nonce}")
    logger.info(f"   LICK Signer: {signer_id}")
    logger.info(f"   Sentinel Trace: {headers['x-sentinel-trace']}")
    logger.info(f"   Route: {headers['x-krpt-route']}")

    endpoints = [
        f"{KORENET_API_URL}/transfer/treasury",
        f"{KORENET_API_URL}/transfer/nostro",
        f"{KORENET_API_URL}/payments/treasury-transfer",
        f"{KORENET_API_URL}/settlement/execute",
        f"{KORENET_API_URL}/settlement/samos/execute",
    ]

    last_error = None
    for endpoint in endpoints:
        try:
            logger.info(f"\n📤 Sending request to: {endpoint}")

            response = requests.post(
                endpoint,
                data=canonical_json,  # Send as canonical JSON string
                headers=headers,
                timeout=120,
                verify=True,  # Self-signed cert
            )

            logger.info(f"   Response Status: {response.status_code}")

            if response.status_code == 200:
                result = response.json()

                logger.info("\n✅ Treasury Transfer Executed Successfully!")
                logger.info(f"   Transfer ID: {result.get('transferId', 'N/A')}")
                logger.info(f"   KoreID: {result.get('koreId', kore_id)}")
                logger.info(
                    f"   Provider Reference: {result.get('providerReference', 'N/A')}"
                )
                logger.info(f"   Status: {result.get('status', 'N/A')}")

                if result.get("blockchainHash"):
                    logger.info(f"   Blockchain Hash: {result['blockchainHash']}")
                if result.get("blockHeight"):
                    logger.info(f"   Block Height: {result['blockHeight']}")

                return {
                    "success": True,
                    "transfer_id": result.get("transferId"),
                    "kore_id": result.get("koreId", kore_id),
                    "provider_reference": result.get("providerReference"),
                    "status": result.get("status"),
                    "blockchain_hash": result.get("blockchainHash"),
                    "block_height": result.get("blockHeight"),
                    "mt103_base64": result.get("mt103Base64"),
                    "endpoint": endpoint,
                }
            elif response.status_code == 404:
                logger.warning(f"   Endpoint not found, trying next...")
                last_error = f"404 Not Found: {endpoint}"
                continue
            else:
                logger.error(
                    f"   Error: {response.status_code} - {response.text[:500]}"
                )
                last_error = f"{response.status_code}: {response.text[:200]}"

        except requests.exceptions.RequestException as e:
            logger.error(f"   Request failed: {str(e)}")
            last_error = str(e)
            continue

    raise Exception(f"All treasury transfer endpoints failed. Last error: {last_error}")


def main():
    """Main execution function"""
    logger.info("=" * 80)
    logger.info("R2.5M ZAR PAYMENT TO DR LI STRYDOM AT ABSA")
    logger.info("Universal LICK Authentication (Fixed Format) + JWT Bearer")
    logger.info("=" * 80)

    if not KORENET_PROD_TOKEN:
        logger.error("❌ KORENET_PROD_TOKEN environment variable not set!")
        logger.error("   Please set: export KORENET_PROD_TOKEN='your-jwt-token'")
        sys.exit(1)

    kore_id = generate_kore_id()
    logger.info(f"\n🆔 Generated KoreID: {kore_id}")

    try:
        result = execute_treasury_transfer_with_universal_lick(kore_id)

        logger.info("\n" + "=" * 80)
        logger.info("✅ PAYMENT EXECUTION COMPLETE")
        logger.info("=" * 80)
        logger.info(f"   KoreID: {result['kore_id']}")
        logger.info(f"   Transfer ID: {result['transfer_id']}")
        logger.info(f"   Provider Reference: {result['provider_reference']}")
        logger.info(f"   Status: {result.get('status', 'unknown')}")
        logger.info(f"   Endpoint Used: {result['endpoint']}")
        if result.get("blockchain_hash"):
            logger.info(f"   Blockchain Hash: {result['blockchain_hash']}")
        if result.get("block_height"):
            logger.info(f"   Block Height: {result['block_height']}")
        logger.info(
            f"   Amount: R{PAYMENT_CONFIG['amount']:,.2f} {PAYMENT_CONFIG['currency']}"
        )
        logger.info(f"   Beneficiary: {PAYMENT_CONFIG['beneficiary']['name']}")
        logger.info(f"   Account: {PAYMENT_CONFIG['beneficiary']['account_number']}")
        logger.info(f"   Bank: {PAYMENT_CONFIG['beneficiary']['bank']}")
        logger.info(
            f"   Settlement: {PAYMENT_CONFIG['settlement']['type']} {PAYMENT_CONFIG['settlement']['mode']} via {PAYMENT_CONFIG['settlement']['route']}"
        )
        logger.info("=" * 80)

        if result.get("mt103_base64"):
            mt103_decoded = base64.b64decode(result["mt103_base64"]).decode("utf-8")
            mt103_file = f"/tmp/MT103_{result['kore_id']}.txt"
            with open(mt103_file, "w") as f:
                f.write(mt103_decoded)
            logger.info(f"\n📄 MT103 saved to: {mt103_file}")

        return result

    except Exception as e:
        logger.error(f"\n❌ Payment execution failed: {str(e)}")
        sys.exit(1)


if __name__ == "__main__":
    main()
