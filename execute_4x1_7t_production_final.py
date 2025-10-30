#!/usr/bin/env python3
"""
Execute 4 x 1.7 Trillion EUR S2S IBAN Transfers from Mahkota Vault to UBS Switzerland
PRODUCTION MODE - REAL TRANSFERS WITH COMPREHENSIVE DOCUMENTATION

Uses the new /api/transfer/execute endpoint with proper S2SIbanTransferRequest model
"""

import requests
import json
import hmac
import hashlib
import time
import uuid
from datetime import datetime, timezone
import logging

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

API_BASE_URL = "https://api.korenet.cloud"
TRANSFER_ENDPOINT = f"{API_BASE_URL}/api/transfer/execute"
HEALTH_ENDPOINT = f"{API_BASE_URL}/health"

JWT_TOKEN = "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJzdXBlcmFkbWluQGtvcmVuZXQuY2xvdWQiLCJlbWFpbCI6InN1cGVyYWRtaW5Aa29yZW5ldC5jbG91ZCIsIm5hbWUiOiJLb3JlTmV0IFN1cGVyYWRtaW4iLCJyb2xlcyI6ImtvcmV2YXVsdC53cml0ZSx0cmFuc2ZlcnMucmVhZCx0cmFuc2ZlcnMud3JpdGUsc2V0dGxlbWVudC53cml0ZSx1bGwud3JpdGUsbGljay5leGVjdXRlLGJsb2NrY2hhaW4ucHJvZHVjdGlvbixzdXBlcmFkbWluLHMyc2liYW4uZXhlY3V0ZSxrb3JldmF1bHQucmVhZCxwZGYudmlldyx2YXVsdF9hZG1pbjphY2Nlc3Msc2V0dGxlbWVudC5maW5hbGl6ZSxjb21wbGlhbmNlOm92ZXJyaWRlLGF1ZGl0OndyaXRlIiwicGVybWlzc2lvbnMiOlsidmF1bHQ6Y3JlYXRlIiwidmF1bHQ6cmVhZCIsInZhdWx0OndyaXRlIiwidmF1bHQ6ZGVsZXRlIiwidHJhbnNmZXI6ZXhlY3V0ZSIsInRyYW5zZmVyOnJlYWQiLCJ0cmFuc2Zlcjp3cml0ZSIsInNldHRsZW1lbnQ6ZmluYWxpemUiLCJzZXR0bGVtZW50OndyaXRlIiwidWxsOmJyb2FkY2FzdCIsInVsbDp3cml0ZSIsImxpY2s6c2lnbiIsImxpY2s6ZXhlY3V0ZSIsImJsb2NrY2hhaW46cHJvZHVjdGlvbiIsImJsb2NrY2hhaW46d3JpdGUiLCJjb21wbGlhbmNlOm92ZXJyaWRlIiwiY29tcGxpYW5jZTp3cml0ZSIsImF1ZGl0OndyaXRlIiwiYXVkaXQ6cmVhZCIsInMyczpleGVjdXRlIiwiczJzaWJhbjpleGVjdXRlIiwib3JjaGVzdHJhdG9yOmV4ZWN1dGUiLCJvcmNoZXN0cmF0b3I6d3JpdGUiLCJraXA6Z2VuZXJhdGUiLCJraXA6d3JpdGUiLCJwZGY6Z2VuZXJhdGUiLCJwZGY6dmlldyIsInZhdWx0X2FkbWluOmFjY2VzcyIsInZhdWx0X2FkbWluOndyaXRlIl0sImlzcyI6ImtvcmVuZXQuY2xvdWQiLCJhdWQiOiJhcGkua29yZW5ldC5jbG91ZCIsImlhdCI6MTc2MTgyNDU5MywiZXhwIjoxNzYxOTk3MzkzLCJuYmYiOjE3NjE4MjQ1OTMsImp0aSI6IjhmZWVjNTBkLTI4OTMtNDlmZi04ZjRlLTAwMzljMjdjMTBjNCIsInN1cGVyYWRtaW5PdmVycmlkZSI6dHJ1ZSwicHJvZHVjdGlvbk1vZGUiOnRydWUsImF1dG9BcHByb3ZhbCI6dHJ1ZSwiYnlwYXNzTGlja1ZhbGlkYXRpb24iOmZhbHNlLCJlbmhhbmNlZFBlcm1pc3Npb25zIjp0cnVlLCJ2YXVsdEFkbWluIjp0cnVlLCJzZXR0bGVtZW50QXV0aG9yaXR5Ijp0cnVlfQ.uqr_DeVRALraKMfVKQyfL7RlipfKRHeqE1LHGyeSiKE"

LICK_HMAC_SECRET = "jxE9d4jkcblx1DHgQ3myWOzGSIgvikn1cB/8NpuRang="

MAHKOTA_VAULT_ID = "MAHKOTA-VAULT-20251018225553"
INVESTEC_NOSTRO = "INVESTEC-NOSTRO-MARJORIE-20B"
TRANSFER_AMOUNT = 1700000000000.00  # 1.7 Trillion EUR
CURRENCY = "EUR"
NUM_PAYMENTS = 4

UBS_BENEFICIARY = {
    "name": "Oracle Masterclass",
    "account": "dbe20edc8712ac3e471446db",
    "iban": "CH93 0076 2011 6238 5295 7",
    "swiftBic": "UBSWCHZH80A",
    "bankName": "UBS Switzerland",
    "address": "Europaallee 23, 8004 Zürich, Switzerland",
    "city": "Zürich",
    "country": "Switzerland",
    "postalCode": "8004"
}

REQUIRED_SIGNERS = [
    "General Benjii",
    "BW Maiden",
    "settlement.executor@korenet.vip"
]


def generate_lick_signature(body_str, timestamp_seconds):
    """
    Generate LICK HMAC-SHA256 signature
    Format: HMAC-SHA256(secret, body + "\n" + timestamp)
    Returns: lowercase hex string
    """
    key = LICK_HMAC_SECRET.encode('utf-8')
    message = f"{body_str}\n{timestamp_seconds}".encode('utf-8')
    signature = hmac.new(key, message, hashlib.sha256).hexdigest()
    
    logger.info(f"🔐 LICK Signature Generated:")
    logger.info(f"   Timestamp: {timestamp_seconds}")
    logger.info(f"   Body length: {len(body_str)} bytes")
    logger.info(f"   Signature: {signature[:20]}...")
    
    return signature


def execute_transfer(payment_number):
    """Execute a single S2S IBAN transfer"""
    logger.info(f"\n{'='*80}")
    logger.info(f"🚀 EXECUTING PAYMENT {payment_number}/4")
    logger.info(f"{'='*80}")
    
    uetr = str(uuid.uuid4())
    kore_id = f"KORE-TXN-{uuid.uuid4().hex[:8].upper()}-{uuid.uuid4().hex[:4].upper()}"
    
    payload = {
        "koreId": kore_id,
        "uetr": uetr,
        "amount": TRANSFER_AMOUNT,
        "currency": CURRENCY,
        "originatorName": "Mahkota Ledger Sovereign Perpetual Vault",
        "originatorAccount": INVESTEC_NOSTRO,
        "beneficiaryName": UBS_BENEFICIARY["name"],
        "beneficiaryAccount": UBS_BENEFICIARY["account"],
        "beneficiaryIban": UBS_BENEFICIARY["iban"],
        "beneficiarySwiftBic": UBS_BENEFICIARY["swiftBic"],
        "beneficiaryAddress": UBS_BENEFICIARY["address"],
        "reference": f"S2S IBAN Transfer {payment_number}/4 - Mahkota to UBS Switzerland - {kore_id}",
        "priority": "COMPLIANCE",
        "requireAmlCheck": True,
        "requireSanctionsScreening": True,
        "useEscrow": False,
        "flashSettlement": True,
        "signers": REQUIRED_SIGNERS
    }
    
    body_str = json.dumps(payload, separators=(',', ':'), ensure_ascii=False, sort_keys=True)
    
    timestamp_seconds = int(time.time())
    lick_sig = generate_lick_signature(body_str, timestamp_seconds)
    
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {JWT_TOKEN}",
        "x-lick-ts": str(timestamp_seconds),
        "x-lick-sig": lick_sig,
        "x-sentinel-trace": str(uuid.uuid4()),
        "idempotency_key": str(uuid.uuid4())
    }
    
    logger.info(f"📡 Sending to: {TRANSFER_ENDPOINT}")
    logger.info(f"   UETR: {uetr}")
    logger.info(f"   KoreID: {kore_id}")
    logger.info(f"   Amount: EUR {TRANSFER_AMOUNT:,.2f}")
    logger.info(f"   Beneficiary: {UBS_BENEFICIARY['name']}")
    logger.info(f"   IBAN: {UBS_BENEFICIARY['iban']}")
    logger.info(f"   SWIFT/BIC: {UBS_BENEFICIARY['swiftBic']}")
    
    try:
        response = requests.post(
            TRANSFER_ENDPOINT,
            data=body_str,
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
            logger.info(f"   Settlement Rail: {result.get('settlementRail', 'N/A')}")
            logger.info(f"   MT103 Reference: {result.get('mt103Reference', 'N/A')}")
            logger.info(f"   PDF Enqueued: {result.get('pdfEnqueued', False)}")
            
            with open(f"/home/ubuntu/repos/KoreNet/payment_{payment_number}_success.json", 'w') as f:
                json.dump(result, f, indent=2)
            
            return {
                "paymentNumber": payment_number,
                "status": "SUCCESS",
                "uetr": uetr,
                "koreId": kore_id,
                "trn": result.get('trn'),
                "settlementStatus": result.get('settlementStatus'),
                "mt103Reference": result.get('mt103Reference'),
                "pdfPath": result.get('pdfPath'),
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
                "statusCode": response.status_code,
                "uetr": uetr,
                "koreId": kore_id
            }
            
    except Exception as e:
        logger.error(f"❌ PAYMENT {payment_number} EXCEPTION: {str(e)}")
        return {
            "paymentNumber": payment_number,
            "status": "EXCEPTION",
            "error": str(e),
            "uetr": uetr,
            "koreId": kore_id
        }


def main():
    logger.info("="*80)
    logger.info("MAHKOTA VAULT → UBS SWITZERLAND S2S IBAN TRANSFERS")
    logger.info("4 x 1.7 Trillion EUR Payments - PRODUCTION MODE")
    logger.info("🔴 REAL TRANSFERS WITH COMPREHENSIVE DOCUMENTATION 🔴")
    logger.info("="*80)
    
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
    logger.info("="*80)
    
    successful = [r for r in results if r["status"] == "SUCCESS"]
    failed = [r for r in results if r["status"] != "SUCCESS"]
    
    logger.info(f"✅ Successful: {len(successful)}/{NUM_PAYMENTS}")
    logger.info(f"❌ Failed: {len(failed)}/{NUM_PAYMENTS}")
    
    if successful:
        logger.info("\n✅ Successful Payments:")
        for r in successful:
            logger.info(f"  Payment {r['paymentNumber']}: TRN={r.get('trn', 'N/A')}, UETR={r['uetr']}")
    
    if failed:
        logger.info("\n❌ Failed Payments:")
        for r in failed:
            logger.info(f"  Payment {r['paymentNumber']}: {r.get('error', 'Unknown error')[:200]}")
    
    report = {
        "executionTime": datetime.now(timezone.utc).isoformat(),
        "totalPayments": NUM_PAYMENTS,
        "successful": len(successful),
        "failed": len(failed),
        "totalAmount": TRANSFER_AMOUNT * NUM_PAYMENTS,
        "currency": CURRENCY,
        "originatorAccount": INVESTEC_NOSTRO,
        "beneficiary": UBS_BENEFICIARY,
        "results": results
    }
    
    report_path = "/home/ubuntu/repos/KoreNet/4x1_7t_production_execution_report.json"
    with open(report_path, 'w') as f:
        json.dump(report, f, indent=2)
    
    logger.info(f"\n✅ Execution complete. Report saved to: {report_path}")
    
    return results


if __name__ == "__main__":
    main()
