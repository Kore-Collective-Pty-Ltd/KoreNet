#!/usr/bin/env python3
"""
Execute 100M USD Citibank production transfer using direct API with JWT_BEARER
"""
import datetime
import json
import logging
import os
import sys
import time
import uuid

import requests

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

# Use existing JWT_BEARER from environment
JWT_BEARER = os.getenv("JWT_BEARER", "")
API_BASE_URL = "https://api.korenet.cloud/api/v1"

# Transaction details
timestamp = datetime.datetime.now(datetime.timezone.utc)
kore_id = f"KORE-TXN-{hex(int(time.time()))[2:].upper()}-{hex(hash(str(datetime.datetime.now())))[-8:].upper()}"
uetr = str(uuid.uuid4())
trn = f"PAY-{timestamp.strftime('%Y%m%d')}-{hex(hash(str(time.time())))[-8:].upper()}"

logger.info("=" * 80)
logger.info("🚀 EXECUTING 100M USD CITIBANK PRODUCTION TRANSFER")
logger.info("=" * 80)
logger.info(f"KoreID: {kore_id}")
logger.info(f"UETR: {uetr}")
logger.info(f"TRN: {trn}")
logger.info(f"Amount: USD 100,000,000.00")
logger.info(f"Beneficiary: CITIBANK (CITIUS33), Account: 6882748164")
logger.info("=" * 80)

# Prepare transfer payload
transfer_payload = {
    "sourceVaultId": "INVESTEC-NOSTRO-MARJORIE-20B",
    "destinationBank": "CITIBANK",
    "destinationSwift": "CITIUS33",
    "destinationAccount": "6882748164",
    "destinationRoutingAba": "021000089",
    "amount": 100000000.00,
    "currency": "USD",
    "reference": trn,
    "purposeCode": "LOAN",
    "koreId": kore_id,
    "uetr": uetr,
    "settlementType": "T+0",
    "priority": "HIGH",
    "escrowEnabled": True,
    "forceCredit": True,
    "ackRequest": True,
    "signers": ["bryan-maiden", "general-benjii"],
    "autoApprove": True,
    "metadata": {
        "beneficiary": {
            "bank_name": "CITIBANK",
            "swift_code": "CITIUS33",
            "account_number": "6882748164",
            "routing_aba": "021000089",
            "street_address": "660 5TH AVE",
            "city": "NEW YORK",
            "state": "NY",
            "postal_code": "10103",
        },
        "riskClassification": "international",
        "productionMode": True,
        "flashSettlement": True,
    },
}

headers = {
    "Authorization": f"Bearer {JWT_BEARER}",
    "Content-Type": "application/json",
    "X-KoreNet-Client": "citibank-settlement/v1.0",
}

# Try nostro transfer endpoint
endpoint = f"{API_BASE_URL}/transfer/nostro-transfer"
logger.info(f"📡 Executing transfer to: {endpoint}")

try:
    response = requests.post(
        endpoint, json=transfer_payload, headers=headers, timeout=120, verify=True
    )

    logger.info(f"📊 Transfer Response Status: {response.status_code}")
    logger.info(f"📄 Response: {response.text}")

    if response.status_code in [200, 201, 202]:
        logger.info("✅ 100M USD VAULT TRANSFER SUCCESSFUL!")
        try:
            result = response.json()
            transaction_id = result.get("transactionId", result.get("id", trn))
            logger.info(f"🆔 Transaction ID: {transaction_id}")

            # Save result
            with open(
                f"citibank_100m_production_result_{timestamp.strftime('%Y%m%d_%H%M%S')}.json",
                "w",
            ) as f:
                json.dump(
                    {
                        "success": True,
                        "kore_id": kore_id,
                        "uetr": uetr,
                        "trn": trn,
                        "transaction_id": transaction_id,
                        "amount": 100000000.00,
                        "currency": "USD",
                        "timestamp": timestamp.isoformat(),
                        "response": result,
                    },
                    f,
                    indent=2,
                )

            sys.exit(0)
        except json.JSONDecodeError:
            logger.info("✅ TRANSFER SUCCESSFUL (No JSON response)")
            sys.exit(0)
    else:
        logger.error(f"❌ Transfer failed: {response.status_code} - {response.text}")
        sys.exit(1)

except requests.exceptions.RequestException as e:
    logger.error(f"❌ Transfer error: {str(e)}")
    sys.exit(1)
