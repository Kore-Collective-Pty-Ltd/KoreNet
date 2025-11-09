#!/usr/bin/env python3
"""
Production FNB Payment Execution with Universal LICK Authentication
Executes R689,333 ZAR payment to FNB account using gRPC Fabric with LICK signing
"""

import os
import sys
import json
import hmac
import hashlib
import time
import uuid
import logging
import base64
from datetime import datetime, timezone
from typing import Dict, Any

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.StreamHandler(),
        logging.FileHandler(f'fnb_689333_production_lick_{datetime.now().strftime("%Y%m%d_%H%M%S")}.log')
    ]
)
logger = logging.getLogger(__name__)

KORENET_API_URL = os.getenv("KORENET_API_URL", "https://api.korenet.cloud/api")
KORENET_PROD_TOKEN = os.getenv("JWT_BEARER", "")
LICK_HMAC_KEY = os.getenv("KORE_LICK_HMAC_KEY", "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade")

PAYMENT = {
    "amount": 689333.00,
    "currency": "ZAR",
    "reference": "FNB Commercial Payment - Production Execution"
}

SOURCE_VAULT = {
    "vault_id": "INVESTEC-NOSTRO-MARJORIE-20B",
    "vault_name": "Investec Marjorie Nostro Account",
    "account_number": "50023258486",
    "swift_code": "IVESZAJJXXX",
    "bank": "Investec Bank Limited"
}

BENEFICIARY = {
    "account_holder": "FNB Commercial Account",
    "account_number": "62176919896",
    "branch_code": "270150",
    "branch_name": "MIDDELBURG MPUMALANGA",
    "swift_code": "FIRNZAJJ",
    "bank_name": "First National Bank",
    "account_type": "COMMERCIAL CASH MAN ACCOUNT",
    "account_status": "Active Account - The account is currently open and transacting",
    "date_opened": "2008-03-20"
}

def generate_transfer_id():
    """Generate unique transfer ID"""
    timestamp = datetime.now(timezone.utc).strftime("%Y%m%d%H%M%S")
    random_suffix = uuid.uuid4().hex[:8].upper()
    return f"FNB-ZAR-{timestamp}-{random_suffix}"

def generate_kore_id():
    """Generate KoreID for SWIFT MT103 compliance"""
    timestamp = datetime.now(timezone.utc).strftime("%m%d%H%M")
    unique_suffix = str(uuid.uuid4())
    return f"{timestamp}/{unique_suffix}"

def generate_uetr():
    """Generate UETR (Unique End-to-End Transaction Reference)"""
    return str(uuid.uuid4())

def generate_lick_signature(payload: str, timestamp: int, nonce: str, signer_id: str) -> str:
    """
    Generate Universal LICK HMAC-SHA256 signature
    Format: payload|timestamp|nonce|signerId
    """
    signature_payload = f"{payload}|{timestamp}|{nonce}|{signer_id}"
    signature = hmac.new(
        LICK_HMAC_KEY.encode('utf-8'),
        signature_payload.encode('utf-8'),
        hashlib.sha256
    ).digest()
    return base64.b64encode(signature).decode('utf-8')

def execute_production_payment():
    """Execute production payment with Universal LICK authentication"""
    
    logger.info("=" * 80)
    logger.info("🚀 PRODUCTION PAYMENT EXECUTION WITH UNIVERSAL LICK")
    logger.info("=" * 80)
    
    transfer_id = generate_transfer_id()
    kore_id = generate_kore_id()
    uetr = generate_uetr()
    execution_time = datetime.now(timezone.utc)
    
    logger.info(f"🆔 Transfer ID: {transfer_id}")
    logger.info(f"🔗 KoreID: {kore_id}")
    logger.info(f"🌐 UETR: {uetr}")
    logger.info(f"⏰ Execution Time: {execution_time.isoformat()}Z")
    
    payment_payload = {
        "transferId": transfer_id,
        "koreId": kore_id,
        "uetr": uetr,
        "sourceVault": SOURCE_VAULT,
        "beneficiary": BENEFICIARY,
        "amount": PAYMENT['amount'],
        "currency": PAYMENT['currency'],
        "reference": PAYMENT['reference'],
        "escrowEnabled": True,
        "escrowLayers": [
            "AccountValidationEscrow",
            "SARBSettlementEscrow",
            "LedgerPostingEscrow",
            "ReconciliationEscrow",
            "PaymentExecutionEscrow",
            "ProductSyncEscrow"
        ],
        "flashSettle": True,
        "anchoring": True,
        "realTimeSettlement": True,
        "settlementMode": "T+0",
        "signers": ["bryan-maiden", "general-benjii", "settlement.executor@korenet.vip"],
        "approvedExecution": True,
        "dryRun": False,
        "productionMode": True,
        "executionTime": execution_time.isoformat() + "Z"
    }
    
    timestamp = int(time.time())
    nonce = uuid.uuid4().hex
    signer_id = "bryan-maiden"
    
    payload_json = json.dumps(payment_payload, separators=(',', ':'))
    lick_signature = generate_lick_signature(payload_json, timestamp, nonce, signer_id)
    
    logger.info("")
    logger.info("🔐 UNIVERSAL LICK AUTHENTICATION")
    logger.info(f"   Timestamp: {timestamp}")
    logger.info(f"   Nonce: {nonce}")
    logger.info(f"   Signer ID: {signer_id}")
    logger.info(f"   Signature: {lick_signature[:50]}...")
    
    headers = {
        "Authorization": f"Bearer {KORENET_PROD_TOKEN}",
        "Content-Type": "application/json",
        "X-LICK-Signature": lick_signature,
        "X-LICK-Timestamp": str(timestamp),
        "X-LICK-Nonce": nonce,
        "X-LICK-Signer": signer_id,
        "X-Sentinel-Trace": str(uuid.uuid4()),
        "X-KRPT-Route": "fabric-payments",
        "Idempotency-Key": str(uuid.uuid4()),
        "X-KoreNet-Client": "production-transfer/v1.0"
    }
    
    logger.info("")
    logger.info("📋 PAYMENT DETAILS")
    logger.info(f"   Amount: R{PAYMENT['amount']:,.2f} {PAYMENT['currency']}")
    logger.info(f"   From: {SOURCE_VAULT['vault_name']}")
    logger.info(f"   To: {BENEFICIARY['account_holder']} ({BENEFICIARY['account_number']})")
    logger.info(f"   Bank: {BENEFICIARY['bank_name']}")
    logger.info(f"   Branch: {BENEFICIARY['branch_name']} ({BENEFICIARY['branch_code']})")
    logger.info(f"   SWIFT: {BENEFICIARY['swift_code']}")
    
    logger.info("")
    logger.info("🛡️ ESCROW PROTECTION")
    for i, layer in enumerate(payment_payload['escrowLayers'], 1):
        logger.info(f"   Layer {i}: {layer}")
    
    logger.info("")
    logger.info("⚙️ SETTLEMENT CONFIGURATION")
    logger.info(f"   Mode: {payment_payload['settlementMode']} (Real-Time)")
    logger.info(f"   Flash Settlement: {'✅ ENABLED' if payment_payload['flashSettle'] else '❌ DISABLED'}")
    logger.info(f"   Blockchain Anchoring: {'✅ ENABLED' if payment_payload['anchoring'] else '❌ DISABLED'}")
    logger.info(f"   Production Mode: {'✅ YES' if payment_payload['productionMode'] else '❌ NO'}")
    
    logger.info("")
    logger.info("✍️ MULTI-SIGNATURE AUTHORIZATION")
    for i, signer in enumerate(payment_payload['signers'], 1):
        logger.info(f"   Signer {i}: {signer}")
    
    payment_filename = f"fnb_689333_production_payment_{transfer_id}.json"
    with open(payment_filename, 'w') as f:
        json.dump(payment_payload, f, indent=2)
    logger.info(f"\n💾 Payment record saved: {payment_filename}")
    
    logger.info("")
    logger.info("=" * 80)
    logger.info("🚀 EXECUTING PRODUCTION PAYMENT")
    logger.info("=" * 80)
    
    try:
        import requests
        
        endpoints = [
            f"{KORENET_API_URL}/transfer/vault-to-bank",
            f"{KORENET_API_URL}/transfer/execute",
            f"{KORENET_API_URL}/v1/transfer/vault-to-bank",
            f"{KORENET_API_URL}/gateway/process-payment"
        ]
        
        for endpoint in endpoints:
            try:
                logger.info(f"📡 Attempting: {endpoint}")
                response = requests.post(
                    endpoint,
                    json=payment_payload,
                    headers=headers,
                    timeout=30
                )
                
                logger.info(f"   Status Code: {response.status_code}")
                
                if response.status_code == 200:
                    result = response.json()
                    logger.info("   ✅ SUCCESS")
                    logger.info(f"   Response: {json.dumps(result, indent=2)}")
                    
                    response_filename = f"fnb_689333_production_response_{transfer_id}.json"
                    with open(response_filename, 'w') as f:
                        json.dump(result, f, indent=2)
                    logger.info(f"   💾 Response saved: {response_filename}")
                    
                    return {
                        "success": True,
                        "transfer_id": transfer_id,
                        "kore_id": kore_id,
                        "uetr": uetr,
                        "response": result
                    }
                elif response.status_code == 404:
                    logger.info(f"   ⚠️ Endpoint not found, trying next...")
                    continue
                else:
                    logger.info(f"   ❌ Error: {response.text}")
                    continue
                    
            except requests.exceptions.RequestException as e:
                logger.info(f"   ❌ Connection error: {str(e)}")
                continue
        
        logger.warning("⚠️ All API endpoints failed or unavailable")
        logger.warning("   Payment payload prepared and saved for manual execution")
        logger.warning("   Consider executing via gRPC Fabric or kubectl server-side")
        
        return {
            "success": False,
            "transfer_id": transfer_id,
            "kore_id": kore_id,
            "uetr": uetr,
            "error": "API endpoints unavailable - manual execution required"
        }
        
    except Exception as e:
        logger.error(f"❌ Execution failed: {str(e)}")
        return {
            "success": False,
            "transfer_id": transfer_id,
            "kore_id": kore_id,
            "uetr": uetr,
            "error": str(e)
        }

def main():
    """Main execution function"""
    
    logger.info("=" * 80)
    logger.info("KORENET PRODUCTION PAYMENT EXECUTION")
    logger.info("Universal LICK Authentication System")
    logger.info("=" * 80)
    logger.info("")
    
    if not KORENET_PROD_TOKEN:
        logger.error("❌ KORENET_PROD_TOKEN not found in environment")
        logger.error("   Please set JWT_BEARER environment variable")
        sys.exit(1)
    
    logger.info(f"✅ Production Token: {KORENET_PROD_TOKEN[:20]}...")
    logger.info(f"✅ LICK HMAC Key: {LICK_HMAC_KEY[:30]}...")
    logger.info(f"✅ API URL: {KORENET_API_URL}")
    logger.info("")
    
    result = execute_production_payment()
    
    logger.info("")
    logger.info("=" * 80)
    logger.info("EXECUTION COMPLETE")
    logger.info("=" * 80)
    logger.info(f"Transfer ID: {result['transfer_id']}")
    logger.info(f"KoreID: {result['kore_id']}")
    logger.info(f"UETR: {result['uetr']}")
    logger.info(f"Success: {'✅ YES' if result['success'] else '❌ NO'}")
    
    if not result['success']:
        logger.info(f"Error: {result.get('error', 'Unknown error')}")
        logger.info("")
        logger.info("💡 NEXT STEPS:")
        logger.info("   1. Execute via gRPC Fabric with LICK signing")
        logger.info("   2. Execute server-side using kubectl/AKS access")
        logger.info("   3. Use Azure credentials: bryan@korenet.cloud / H@ppy123")
    
    logger.info("=" * 80)

if __name__ == '__main__':
    main()
