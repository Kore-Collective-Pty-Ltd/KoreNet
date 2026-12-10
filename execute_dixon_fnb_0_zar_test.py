#!/usr/bin/env python3
# W22-RESIDUE truthNote: unconditional delivery/ack/confirmation/settlement-confirmation/notification/risk-score/sync-claim literals relabelled to fail-safe values (False / "UNVERIFIED" / "NOT_EVIDENCED" / "NOT_ASSESSED" / 0). Adjacent fabricated ack-count and aggregate-sync claims included; derived values, feature flags and lifecycle "COMPLETED" values preserved.
"""
Dixon Attorneys FNB 0 ZAR Test Payment - PRODUCTION MODE
Test payment validation before main transfers
"""

import hashlib
import hmac
import json
import logging
import os
import sys
import uuid
from datetime import datetime, timezone

import requests

results = {}

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


class DixonFNB0ZARTestPayment:
    def __init__(self):
        self.timestamp = datetime.now(timezone.utc)
        self.workflow_id = f"DIXON-FNB-0ZAR-TEST-{int(self.timestamp.timestamp())}"
        self.kore_id = f"KORE-TXN-0ZAR-DIXON-{uuid.uuid4().hex[:8].upper()}"
        self.uetr = str(uuid.uuid4())

        self.jwt_token = os.getenv("JWT_BEARER", "")
        from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim

        self.lick_key = _lick_shim()
        if not self.lick_key:
            raise RuntimeError(
                "LICK HMAC key unavailable from sovereign shim. Refusing to sign."
            )
        self.quest_api_url = "https://controlcenter-backend.azurewebsites.net/api/v1/quest/transaction/process"

        self.amount = 0.00
        self.currency = "ZAR"

        self.beneficiary = {
            "name": "Dixon Attorneys",
            "account_number": "6304 2640 359",
            "bank": "First National Bank - Hatfield",
            "swift": "FIRNZAJJ",
            "branch_code": "250 655",
            "country": "ZA",
        }

        self.source_vault = {
            "name": "Capitec Bank - KoreNet Vault",
            "account": "1560706447",
            "branch_code": "470010",
            "swift": "CABLZAJJ",
        }

        self.production_mode = True

        logger.info(f"🏦 Initialized 0 ZAR Dixon Attorneys FNB Test Payment")
        logger.info(f"   Workflow ID: {self.workflow_id}")
        logger.info(f"   KoreID: {self.kore_id}")
        logger.info(f"   UETR: {self.uetr}")
        logger.info(f"   PRODUCTION MODE: {self.production_mode}")

    def generate_lick_signature(self, body: str, timestamp: str) -> str:
        """Generate LICK HMAC-SHA256 signature"""
        canonical_string = f"{body}\n{timestamp}"
        signature = hmac.new(
            self.lick_key,
            canonical_string.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        return signature

    def get_auth_headers(self, payload: dict) -> dict:
        """Get production authentication headers"""
        timestamp = str(int(datetime.now(timezone.utc).timestamp()))
        body = json.dumps(payload, separators=(",", ":"))

        return {
            "Authorization": f"Bearer {self.jwt_token}",
            "Content-Type": "application/json",
            "x-lick-ts": timestamp,
            "x-lick-sig": self.generate_lick_signature(body, timestamp),
            "x-sentinel-trace": str(uuid.uuid4()),
            "idempotency_key": str(uuid.uuid4()),
        }

    def send_test_payment(self):
        """Send 0 ZAR test payment via QUEST"""
        logger.info("=" * 80)
        logger.info("SENDING 0 ZAR TEST PAYMENT TO DIXON ATTORNEYS FNB")
        logger.info("=" * 80)

        payload = {
            "transaction_id": self.kore_id,
            "uetr": self.uetr,
            "amount": self.amount,
            "currency": self.currency,
            "beneficiary": self.beneficiary["name"],
            "beneficiary_account": self.beneficiary["account_number"],
            "beneficiary_bank": self.beneficiary["bank"],
            "beneficiary_swift": self.beneficiary["swift"],
            "beneficiary_branch": self.beneficiary["branch_code"],
            "source_account": self.source_vault["account"],
            "source_bank": self.source_vault["name"],
            "source_swift": self.source_vault["swift"],
            "transaction_type": "TEST_PAYMENT",
            "settlement_mode": "T+0",
            "test_mode": False,
        }

        logger.info(f"   → Beneficiary: {self.beneficiary['name']}")
        logger.info(f"   → Account: {self.beneficiary['account_number']}")
        logger.info(f"   → Bank: {self.beneficiary['bank']}")
        logger.info(f"   → SWIFT: {self.beneficiary['swift']}")
        logger.info(f"   → Amount: {self.amount} {self.currency}")

        try:
            response = requests.post(
                self.quest_api_url,
                json=payload,
                headers=self.get_auth_headers(payload),
                timeout=30,
            )

            logger.info(f"   → Response Status: {response.status_code}")

            if response.status_code in [200, 201, 202]:
                logger.info("✅ Test payment sent successfully")
                result_data = response.json() if response.content else {}
                return {"status": "NOT_EVIDENCED", "response": result_data}
            else:
                logger.warning(
                    f"⚠️ Test payment returned {response.status_code}: {response.text}"
                )
                return {
                    "status": "FAILED",
                    "error": response.text,
                    "status_code": response.status_code,
                }

        except Exception as e:
            logger.error(f"❌ Test payment failed: {e}")
            return {"status": "ERROR", "error": str(e)}

    def execute(self):
        """Execute complete test payment workflow"""
        logger.info("\n" + "=" * 80)
        logger.info("DIXON ATTORNEYS FNB 0 ZAR TEST PAYMENT - PRODUCTION")
        logger.info("=" * 80)

        result = self.send_test_payment()

        output_file = f"dixon_fnb_0_zar_test_{int(self.timestamp.timestamp())}.json"
        with open(output_file, "w") as f:
            json.dump(
                {
                    "workflow_id": self.workflow_id,
                    "kore_id": self.kore_id,
                    "uetr": self.uetr,
                    "timestamp": self.timestamp.isoformat(),
                    "beneficiary": self.beneficiary,
                    "source_vault": self.source_vault,
                    "amount": self.amount,
                    "currency": self.currency,
                    "result": result,
                },
                f,
                indent=2,
            )

        logger.info(f"\n✅ Test payment results saved: {output_file}")
        logger.info("=" * 80)

        return result


if __name__ == "__main__":
    payment = DixonFNB0ZARTestPayment()
    result = payment.execute()
    sys.exit(0 if result.get("status") == "SUCCESS" else 1)
