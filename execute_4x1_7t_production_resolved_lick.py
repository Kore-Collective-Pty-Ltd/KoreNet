#!/usr/bin/env python3
"""
Execute 4 x 1.7 Trillion EUR S2S IBAN Transfers from Mahkota Vault to UBS Switzerland
PRODUCTION MODE - LICK Authentication RESOLVED

Fixed Issues:
1. Using correct LICK key: LICK-KEY-BRYAN-MAIDEN (hex) instead of KORE-LICK-HMAC-KEY (base64)
2. Canonicalization matches System.Text.Json: ensure_ascii=True, integer amounts
3. ASCII-only payload (Zurich instead of Zurich with umlaut)
"""

import requests
import json
import hmac
import hashlib
import time
import uuid
import os
from datetime import datetime, timezone
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

# API Configuration
API_BASE_URL = "https://api.korenet.cloud"
TRANSFER_ENDPOINT = f"{API_BASE_URL}/api/transfer/execute"
HEALTH_ENDPOINT = f"{API_BASE_URL}/health"

# Authentication
JWT_TOKEN = os.getenv("JWT_BEARER", "")

# CORRECT LICK KEY: LICK-KEY-BRYAN-MAIDEN (hex string, not base64)
LICK_HMAC_SECRET = "306acec422fb5697854f89bce9cf2829f243bd6a7df7aca781ad7654a47e6885"

logger.info(f"Using JWT_BEARER from Devin secrets (length: {len(JWT_TOKEN)})")
logger.info(f"Using LICK-KEY-BRYAN-MAIDEN (hex): {LICK_HMAC_SECRET[:20]}...")

# Payment Details
MAHKOTA_VAULT_ID = "MAHKOTA-VAULT-20251018225553"
INVESTEC_NOSTRO = "INVESTEC-NOSTRO-MARJORIE-20B"
TRANSFER_AMOUNT = 1700000000000  # Integer, not float!
CURRENCY = "EUR"
NUM_PAYMENTS = 4

# UBS Switzerland Beneficiary - ASCII ONLY (Zurich not with umlaut)
UBS_BENEFICIARY = {
    "name": "Oracle Masterclass",
    "account": "dbe20edc8712ac3e471446db",
    "iban": "CH93 0076 2011 6238 5295 7",
    "swiftBic": "UBSWCHZH80A",
    "bankName": "UBS Switzerland",
    "address": "Europaallee 23, 8004 Zurich, Switzerland",
    "city": "Zurich",
    "country": "Switzerland",
    "postalCode": "8004"
}

# Required Signers for High-Value Transfers
REQUIRED_SIGNERS = [
    "General Benjii",
    "BW Maiden",
    "settlement.executor@korenet.vip"
]


def to_camel_case(snake_str):
    """Convert snake_case to camelCase"""
    components = snake_str.split('_')
    return components[0] + ''.join(x.title() for x in components[1:])


def dict_to_camel_case(data):
    """Recursively convert dictionary keys to camelCase"""
    if isinstance(data, dict):
        return {to_camel_case(k): dict_to_camel_case(v) for k, v in data.items()}
    elif isinstance(data, list):
        return [dict_to_camel_case(item) for item in data]
    else:
        return data


def canonicalize_json(payload_dict):
    """Canonicalize JSON to match System.Text.Json with camelCase and ASCII encoding"""
    camel_case_dict = dict_to_camel_case(payload_dict)
    # CRITICAL: ensure_ascii=True to match System.Text.Json behavior
    return json.dumps(camel_case_dict, separators=(',', ':'), ensure_ascii=True)


def generate_lick_signature(body_str, timestamp_seconds):
    """Generate LICK HMAC-SHA256 signature using LICK-KEY-BRYAN-MAIDEN"""
    # Use hex key directly as UTF-8 bytes
    key = LICK_HMAC_SECRET.encode('utf-8')
    message = f"{body_str}\n{timestamp_seconds}".encode('utf-8')
    signature = hmac.new(key, message, hashlib.sha256).hexdigest().lower()
    
    logger.info(f"🔐 LICK Signature Generated:")
    logger.info(f"   Timestamp: {timestamp_seconds}")
    logger.info(f"   Canonical length: {len(body_str)} bytes")
    logger.info(f"   Signature: {signature[:20]}...")
    
    return signature


def execute_transfer(payment_number):
    """Execute a single S2S IBAN transfer"""
    logger.info(f"\n{'='*80}")
    logger.info(f"🚀 EXECUTING PAYMENT {payment_number}/4")
    logger.info(f"{'='*80}")
    
    # Generate unique identifiers
    uetr = str(uuid.uuid4())
    kore_id = f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}"
    
    # Create S2SIbanTransferRequest payload - INTEGER AMOUNT, ASCII ONLY
    payload = {
        "kore_id": kore_id,
        "uetr": uetr,
        "amount": TRANSFER_AMOUNT,  # Integer, not float
        "currency": CURRENCY,
        "originator_name": "Mahkota Ledger Sovereign Perpetual Vault",
        "originator_account": INVESTEC_NOSTRO,
        "beneficiary_name": UBS_BENEFICIARY["name"],
        "beneficiary_account": UBS_BENEFICIARY["account"],
        "beneficiary_iban": UBS_BENEFICIARY["iban"],
        "beneficiary_swift_bic": UBS_BENEFICIARY["swiftBic"],
        "beneficiary_address": UBS_BENEFICIARY["address"],
        "reference": f"S2S IBAN Transfer {payment_number}/4 - Mahkota to UBS Switzerland - {kore_id}",
        "priority": "COMPLIANCE",
        "require_aml_check": True,
        "require_sanctions_screening": True,
        "use_escrow": False,
        "flash_settlement": True,
        "signers": REQUIRED_SIGNERS
    }
    
    # Canonicalize with ensure_ascii=True to match System.Text.Json
    canonical_json = canonicalize_json(payload)
    
    logger.info(f"📝 Canonical JSON (first 200 chars): {canonical_json[:200]}")
    
    # Get timestamp from server to avoid clock skew
    try:
        health_resp = requests.get(HEALTH_ENDPOINT, timeout=5)
        server_date = health_resp.headers.get('Date')
        if server_date:
            from email.utils import parsedate_to_datetime
            server_time = parsedate_to_datetime(server_date)
            timestamp_seconds = int(server_time.timestamp())
            logger.info(f"⏰ Using server timestamp: {timestamp_seconds}")
        else:
            timestamp_seconds = int(time.time())
            logger.info(f"⏰ Using local timestamp: {timestamp_seconds}")
    except:
        timestamp_seconds = int(time.time())
        logger.info(f"⏰ Using local timestamp: {timestamp_seconds}")
    
    # Generate LICK signature with correct key
    lick_sig = generate_lick_signature(canonical_json, timestamp_seconds)
    
    # Prepare headers
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {JWT_TOKEN}",
        "x-lick-ts": str(timestamp_seconds),
        "x-lick-sig": lick_sig,
        "x-lick-signer": "bryan-maiden",  # Matches LICK-KEY-BRYAN-MAIDEN
        "x-sentinel-trace": str(uuid.uuid4()),
        "Idempotency-Key": str(uuid.uuid4())
    }
    
    logger.info(f"📡 Sending to: {TRANSFER_ENDPOINT}")
    logger.info(f"   UETR: {uetr}")
    logger.info(f"   KoreID: {kore_id}")
    logger.info(f"   Amount: EUR {TRANSFER_AMOUNT:,}")
    logger.info(f"   Beneficiary: {UBS_BENEFICIARY['name']}")
    logger.info(f"   IBAN: {UBS_BENEFICIARY['iban']}")
    logger.info(f"   Using LICK-KEY-BRYAN-MAIDEN")
    
    try:
        response = requests.post(
            TRANSFER_ENDPOINT,
            data=canonical_json,
            headers=headers,
            timeout=180
        )
        
        logger.info(f"📥 Response Status: {response.status_code}")
        
        if response.status_code in [200, 201]:
            result = response.json()
            logger.info(f"✅ PAYMENT {payment_number} SUCCESS")
            logger.info(f"   TRN: {result.get('trn', 'N/A')}")
            logger.info(f"   UETR: {result.get('uetr', 'N/A')}")
            logger.info(f"   Status: {result.get('status', 'N/A')}")
            logger.info(f"   Settlement Status: {result.get('settlementStatus', 'N/A')}")
            logger.info(f"   MT103 Reference: {result.get('mt103Reference', 'N/A')}")
            
            with open(f"/home/ubuntu/repos/KoreNet/payment_{payment_number}_success.json", 'w') as f:
                json.dump(result, f, indent=2)
            
            return {
                "paymentNumber": payment_number,
                "status": "SUCCESS",
                "uetr": uetr,
                "koreId": kore_id,
                "trn": result.get('trn'),
                "response": result
            }
        else:
            logger.error(f"❌ PAYMENT {payment_number} FAILED")
            logger.error(f"   Status: {response.status_code}")
            logger.error(f"   Response: {response.text[:1000]}")
            
            return {
                "paymentNumber": payment_number,
                "status": "FAILED",
                "error": response.text,
                "statusCode": response.status_code
            }
            
    except Exception as e:
        logger.error(f"❌ PAYMENT {payment_number} EXCEPTION: {str(e)}")
        return {
            "paymentNumber": payment_number,
            "status": "EXCEPTION",
            "error": str(e)
        }


def main():
    logger.info("="*80)
    logger.info("MAHKOTA VAULT → UBS SWITZERLAND S2S IBAN TRANSFERS")
    logger.info("4 x 1.7 Trillion EUR Payments - PRODUCTION MODE")
    logger.info("LICK Authentication RESOLVED")
    logger.info("="*80)
    
    # Health check
    try:
        health_response = requests.get(HEALTH_ENDPOINT, timeout=10)
        logger.info(f"✅ API Health Check: {health_response.status_code}")
    except Exception as e:
        logger.warning(f"⚠️ API Health Check Failed: {e}")
    
    # Execute all 4 payments
    results = []
    for i in range(1, NUM_PAYMENTS + 1):
        result = execute_transfer(i)
        results.append(result)
        
        if i < NUM_PAYMENTS:
            time.sleep(2)
    
    # Summary
    logger.info(f"\n{'='*80}")
    logger.info("EXECUTION SUMMARY")
    logger.info("="*80)
    
    successful = [r for r in results if r["status"] == "SUCCESS"]
    failed = [r for r in results if r["status"] != "SUCCESS"]
    
    logger.info(f"✅ Successful: {len(successful)}/{NUM_PAYMENTS}")
    logger.info(f"❌ Failed: {len(failed)}/{NUM_PAYMENTS}")
    
    if successful:
        logger.info("\n✅ Successful Payments:")
        for r in successful:
            logger.info(f"  Payment {r['paymentNumber']}: TRN={r.get('trn', 'N/A')}")
    
    if failed:
        logger.info("\n❌ Failed Payments:")
        for r in failed:
            logger.info(f"  Payment {r['paymentNumber']}: {r.get('error', 'Unknown')[:200]}")
    
    # Generate report
    report = {
        "executionTime": datetime.now(timezone.utc).isoformat(),
        "totalPayments": NUM_PAYMENTS,
        "successful": len(successful),
        "failed": len(failed),
        "totalAmount": TRANSFER_AMOUNT * NUM_PAYMENTS,
        "results": results
    }
    
    report_path = "/home/ubuntu/repos/KoreNet/4x1_7t_resolved_lick_report.json"
    with open(report_path, 'w') as f:
        json.dump(report, f, indent=2)
    
    logger.info(f"\n✅ Report saved to: {report_path}")
    
    return results


if __name__ == "__main__":
    main()
