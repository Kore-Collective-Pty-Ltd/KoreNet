#!/usr/bin/env python3
# W22-RESIDUE truthNote: unconditional delivery/ack/confirmation/settlement-confirmation/notification/risk-score/sync-claim literals relabelled to fail-safe values (False / "UNVERIFIED" / "NOT_EVIDENCED" / "NOT_ASSESSED" / 0). Adjacent fabricated ack-count and aggregate-sync claims included; derived values, feature flags and lifecycle "COMPLETED" values preserved.
"""
Capitec 0 ZAR Test Payment to Nkeza Trading - PRODUCTION MODE
Validation payment before main transfer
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

execution_results = []

results = {}

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(levelname)s - %(message)s",
    handlers=[
        logging.FileHandler("capitec_0_zar_test_production.log"),
        logging.StreamHandler(),
    ],
)
logger = logging.getLogger(__name__)


class Capitec0ZARTestProductionTransfer:
    def __init__(self):
        self.timestamp = datetime.now(timezone.utc)
        self.workflow_id = f"CAPITEC-NKEZA-TEST-{int(self.timestamp.timestamp())}"
        self.kore_id = f"KORE-TXN-TEST-NKEZA-{uuid.uuid4().hex[:8].upper()}"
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
            "name": "Nkeza trading and projects pty ltd",
            "account_number": "1051447178",
            "bank": "Capitec Bank",
            "swift": "CABLZAJJ",
            "branch_code": "470010",
            "country": "ZA",
        }

        self.source_vault = {
            "name": "Capitec Bank - KoreNet Vault",
            "account": "1560706447",
            "branch_code": "470010",
            "swift": "CABLZAJJ",
        }

        self.production_mode = True
        self.execution_results = {
            "workflow_id": self.workflow_id,
            "kore_id": self.kore_id,
            "production_mode": True,
            "timestamp": self.timestamp.isoformat(),
            "steps_completed": [],
        }

        logger.info("=" * 80)
        logger.info("CAPITEC 0 ZAR TEST PAYMENT TO NKEZA TRADING - PRODUCTION MODE")
        logger.info("=" * 80)
        logger.info(f"🏦 Workflow ID: {self.workflow_id}")
        logger.info(f"🆔 KoreID: {self.kore_id}")
        logger.info(f"💰 Amount: {self.currency} {self.amount:.2f} (TEST)")
        logger.info(f"🏦 Beneficiary: {self.beneficiary['name']}")
        logger.info(
            f"📊 Account: {self.beneficiary['account_number']} (Branch {self.beneficiary['branch_code']})"
        )
        logger.info(f"🚀 PRODUCTION MODE: {self.production_mode}")
        logger.info("=" * 80)

    def generate_lick_signature(self, body: str, timestamp: str) -> str:
        canonical_string = f"{body}\n{timestamp}"
        signature = hmac.new(
            self.lick_key,
            canonical_string.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        return signature

    def get_auth_headers(self, payload: dict) -> dict:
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

    def execute_test_payment(self):
        logger.info("\n" + "=" * 80)
        logger.info("EXECUTE 0 ZAR TEST PAYMENT (Validation)")
        logger.info("=" * 80)

        test_payload = {
            "transaction_id": self.workflow_id,
            "amount": self.amount,
            "currency": self.currency,
            "source_vault": self.source_vault["account"],
            "source_bank": self.source_vault["swift"],
            "source_account_name": self.source_vault["name"],
            "destination_account": self.beneficiary["account_number"],
            "destination_swift": self.beneficiary["swift"],
            "destination_name": self.beneficiary["name"],
            "destination_branch": self.beneficiary["branch_code"],
            "transfer_type": "TEST_PAYMENT",
            "kore_id": self.kore_id,
            "uetr": self.uetr,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        try:
            headers = self.get_auth_headers(test_payload)
            logger.info(f"📤 Sending test payment to {self.quest_api_url}")
            logger.info(
                f"   Amount: {self.currency} {self.amount:.2f} (VALIDATION ONLY)"
            )
            logger.info(
                f"   Destination: {self.beneficiary['name']} ({self.beneficiary['account_number']})"
            )
            logger.info(f"   Branch: {self.beneficiary['branch_code']}")

            response = requests.post(
                self.quest_api_url, json=test_payload, headers=headers, timeout=60
            )

            logger.info(f"📥 Test payment response status: {response.status_code}")

            if response.status_code == 200:
                result = response.json()
                logger.info("✅ Test payment completed successfully")
                logger.info(
                    f"   Transaction ID: {result.get('transaction_id', self.workflow_id)}"
                )
                self.execution_results["steps_completed"].append(
                    {"step": "test_payment", "status": "NOT_EVIDENCED", "response": result}
                )
                return result
            else:
                logger.warning(f"⚠️ Test payment returned {response.status_code}")
                logger.warning(f"   Response: {response.text}")
                self.execution_results["steps_completed"].append(
                    {
                        "step": "test_payment",
                        "status": "NON_200_RESPONSE",
                        "status_code": response.status_code,
                        "response": response.text,
                    }
                )
                return {
                    "status": "NON_200_RESPONSE",
                    "status_code": response.status_code,
                }

        except Exception as e:
            logger.error(f"❌ Test payment failed: {e}")
            self.execution_results["steps_completed"].append(
                {"step": "test_payment", "status": "ERROR", "error": str(e)}
            )
            return {"status": "ERROR", "error": str(e)}

    def save_results(self):
        logger.info("\n" + "=" * 80)
        logger.info("SAVE TEST PAYMENT RESULTS")
        logger.info("=" * 80)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_dir = f"capitec_0_zar_test_{timestamp}"
        os.makedirs(output_dir, exist_ok=True)

        results_file = os.path.join(
            output_dir, f"test_payment_results_{timestamp}.json"
        )
        with open(results_file, "w") as f:
            json.dump(self.execution_results, f, indent=2)

        logger.info(f"💾 Test payment results saved: {results_file}")
        logger.info(f"📁 Output directory: {output_dir}")

        return output_dir

    def execute_workflow(self):
        logger.info("\n" + "=" * 80)
        logger.info("EXECUTING TEST PAYMENT WORKFLOW")
        logger.info("=" * 80)

        try:
            self.execute_test_payment()
            output_dir = self.save_results()

            logger.info("\n" + "=" * 80)
            logger.info("✅ TEST PAYMENT WORKFLOW COMPLETED")
            logger.info("=" * 80)
            logger.info(f"📁 Output directory: {output_dir}")
            logger.info(f"🆔 Workflow ID: {self.workflow_id}")
            logger.info(f"💰 Amount: {self.currency} {self.amount:.2f} (VALIDATION)")
            logger.info(f"🏦 Beneficiary: {self.beneficiary['name']}")
            logger.info(f"✅ Production Mode: {self.production_mode}")
            logger.info("=" * 80)

            return output_dir

        except Exception as e:
            logger.error(f"\n❌ WORKFLOW FAILED: {e}")
            logger.error(f"   Workflow ID: {self.workflow_id}")
            raise


def main():
    transfer = Capitec0ZARTestProductionTransfer()
    output_dir = transfer.execute_workflow()
    return output_dir


if __name__ == "__main__":
    main()
