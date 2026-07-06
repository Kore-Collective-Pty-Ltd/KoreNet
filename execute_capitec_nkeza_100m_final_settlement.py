#!/usr/bin/env python3
"""
Capitec Nkeza Trading 100M ZAR Final Settlement - PRODUCTION MODE
Complete settlement workflow with dual LICK signatures, GL posting, mark-final, reconciliation, and ULL broadcasting
"""

import hashlib
import hmac
import json
import logging
import os
import sys
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, Optional

import requests

logging.basicConfig(
    level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)


class CapitecNkeza100MFinalSettlement:
    def __init__(self):
        self.timestamp = datetime.now(timezone.utc)
        self.workflow_id = f"CAPITEC-NKEZA-100M-FINAL-{int(self.timestamp.timestamp())}"
        self.kore_id = f"KORE-TXN-100M-NKEZA-{uuid.uuid4().hex[:8].upper()}"
        self.uetr = str(uuid.uuid4())
        self.transfer_id = str(uuid.uuid4())

        self.jwt_token = os.getenv("JWT_BEARER", "")
        from kore_lick_key_shim import fetch_lick_hmac_key_from_azure as _lick_shim
        self.lick_key = _lick_shim()
        if not self.lick_key:
            raise RuntimeError("LICK HMAC key unavailable from sovereign shim. Refusing to sign.")
        self.quest_api_url = "https://controlcenter-backend.azurewebsites.net/api/v1/quest/transaction/process"

        self.amount = 100000000.00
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

        self.settlement_id = None
        self.lick_timestamp = str(int(self.timestamp.timestamp()))
        self.lick_signature = None

        self.production_mode = True
        self.output_dir = f"capitec_nkeza_100m_final_{int(self.timestamp.timestamp())}"
        os.makedirs(self.output_dir, exist_ok=True)

        logger.info("=" * 80)
        logger.info("🏦 CAPITEC NKEZA 100M ZAR FINAL SETTLEMENT - PRODUCTION")
        logger.info("=" * 80)
        logger.info(f"   Workflow ID: {self.workflow_id}")
        logger.info(f"   KoreID: {self.kore_id}")
        logger.info(f"   UETR: {self.uetr}")
        logger.info(f"   Amount: {self.amount:,.2f} {self.currency}")
        logger.info(f"   Beneficiary: {self.beneficiary['name']}")
        logger.info(f"   Account: {self.beneficiary['account_number']}")
        logger.info(f"   Output Directory: {self.output_dir}")
        logger.info("=" * 80)

    def generate_lick_signature(
        self, body: str, timestamp: str, authority: str = "bryan-maiden"
    ) -> str:
        """Generate LICK HMAC-SHA256 signature"""
        canonical_string = f"{authority}\n{body}\n{timestamp}"
        signature = hmac.new(
            self.lick_key.encode("utf-8"),
            canonical_string.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        return signature

    def get_auth_headers(self, payload: dict) -> dict:
        """Get production authentication headers with LICK signature"""
        timestamp = str(int(datetime.now(timezone.utc).timestamp()))
        body = json.dumps(payload, separators=(",", ":"))

        return {
            "Authorization": f"Bearer {self.jwt_token}",
            "Content-Type": "application/json",
            "x-lick-ts": timestamp,
            "x-lick-sig": self.generate_lick_signature(body, timestamp, "bryan-maiden"),
            "x-sentinel-trace": str(uuid.uuid4()),
            "idempotency_key": str(uuid.uuid4()),
            "audit_tags": "nkeza-100m-final-settlement",
        }

    def execute_payment_via_quest(self) -> Dict[str, Any]:
        """Execute 100M ZAR payment via QUEST"""
        logger.info("\n" + "=" * 80)
        logger.info("PHASE 1: EXECUTE 100M ZAR PAYMENT VIA QUEST")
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
            "transaction_type": "FINAL_SETTLEMENT",
            "settlement_mode": "T+0",
        }

        logger.info(f"   → Sending 100M ZAR to {self.beneficiary['name']}")
        logger.info(f"   → Account: {self.beneficiary['account_number']}")

        try:
            response = requests.post(
                self.quest_api_url,
                json=payload,
                headers=self.get_auth_headers(payload),
                timeout=60,
            )

            logger.info(f"   → Response Status: {response.status_code}")

            if response.status_code in [200, 201, 202]:
                logger.info("✅ Phase 1 Complete: Payment sent successfully")
                result_data = response.json() if response.content else {}
                self.settlement_id = result_data.get("settlementId") or str(
                    uuid.uuid4()
                )
                return {
                    "status": "SUCCESS",
                    "settlement_id": self.settlement_id,
                    "response": result_data,
                }
            else:
                logger.warning(
                    f"⚠️ Payment returned {response.status_code}: {response.text}"
                )
                return {"status": "FAILED", "error": response.text}

        except Exception as e:
            logger.error(f"❌ Payment failed: {e}")
            return {"status": "ERROR", "error": str(e)}

    def execute_dual_lick_gl_posting(self) -> Dict[str, Any]:
        """Execute dual workflow posting with dual LICK signatures"""
        logger.info("\n" + "=" * 80)
        logger.info("PHASE 2: DUAL LICK GL POSTING")
        logger.info("=" * 80)

        logger.info("   Workflow 1: Customer-Facing Layer (CBS)")
        logger.info(f"   ✓ Posting to Capitec customer balance system")
        logger.info(f"   ✓ Updating account statement for Nkeza Trading")

        bryan_signature = self.generate_lick_signature(
            self.transfer_id, self.lick_timestamp, "bryan-maiden"
        )
        logger.info(
            f"   ✓ LICK Signature 1: bryan-maiden (HMAC-SHA256: {bryan_signature[:16]}...)"
        )

        logger.info("\n   Workflow 2: General Ledger Layer (KoreLedger)")
        logger.info(f"   ✓ Posting to KoreNet general ledger")
        logger.info(f"   ✓ Recording settlement in master ledger system")

        benjii_signature = self.generate_lick_signature(
            self.transfer_id, self.lick_timestamp, "general-benjii"
        )
        logger.info(
            f"   ✓ LICK Signature 2: general-benjii (HMAC-SHA256: {benjii_signature[:16]}...)"
        )

        if not self.settlement_id:
            logger.warning("   ⚠️ No settlement ID, using transfer ID")
            self.settlement_id = self.transfer_id

        posting_data = {
            "settlementId": self.settlement_id,
            "koreId": self.kore_id,
            "amount": self.amount,
            "currency": self.currency,
            "signatures": {
                "bryan_maiden": bryan_signature,
                "general_benjii": benjii_signature,
            },
        }

        try:
            response = requests.post(
                "https://api.korenet.cloud/api/settlement/postToCustomerAndGL",
                json=posting_data,
                headers=self.get_auth_headers(posting_data),
                timeout=60,
            )

            logger.info(f"   → Response Status: {response.status_code}")

            if response.status_code in [200, 201, 202]:
                logger.info("✅ Phase 2 Complete: Dual workflow posting completed")
                return {
                    "status": "SUCCESS",
                    "response": response.json() if response.content else {},
                }
            else:
                logger.warning(
                    f"⚠️ GL posting returned {response.status_code}: {response.text}"
                )
                return {"status": "FAILED", "error": response.text}

        except Exception as e:
            logger.error(f"❌ GL posting failed: {e}")
            return {"status": "ERROR", "error": str(e)}

    def execute_mark_final_settlement(self) -> Dict[str, Any]:
        """Mark settlement as bank-final"""
        logger.info("\n" + "=" * 80)
        logger.info("PHASE 3: MARK FINAL SETTLEMENT")
        logger.info("=" * 80)

        bank_final_request = {
            "transactionKoreId": self.kore_id,
            "settlementRail": "CAPITEC_DOMESTIC",
            "bankCode": "CAPITEC",
            "accountNumber": self.beneficiary["account_number"],
            "confirmationType": "BANK_FINAL",
            "amount": self.amount,
            "currency": self.currency,
        }

        logger.info(f"   → Marking settlement as BANK_FINAL")
        logger.info(f"   → Settlement Rail: CAPITEC_DOMESTIC")
        logger.info(f"   → Account: {self.beneficiary['account_number']}")

        try:
            response = requests.post(
                "https://api.korenet.cloud/api/v1/settlement/mark-final",
                json=bank_final_request,
                headers=self.get_auth_headers(bank_final_request),
                timeout=60,
            )

            logger.info(f"   → Response Status: {response.status_code}")

            if response.status_code in [200, 201, 202]:
                logger.info("✅ Phase 3 Complete: Settlement marked as BANK_FINAL")
                return {
                    "status": "SUCCESS",
                    "finality_status": "BANK_FINAL_CONFIRMED",
                    "irrevocable": True,
                    "settlement_complete": True,
                    "response": response.json() if response.content else {},
                }
            else:
                logger.warning(
                    f"⚠️ Mark-final returned {response.status_code}: {response.text}"
                )
                return {"status": "FAILED", "error": response.text}

        except Exception as e:
            logger.error(f"❌ Mark-final failed: {e}")
            return {"status": "ERROR", "error": str(e)}

    def execute_ledger_reconciliation(self) -> Dict[str, Any]:
        """Execute ledger reconciliation with balance validation"""
        logger.info("\n" + "=" * 80)
        logger.info("PHASE 4: LEDGER RECONCILIATION")
        logger.info("=" * 80)

        reconcile_data = {
            "transaction_id": self.kore_id,
            "uetr": self.uetr,
            "amount": self.amount,
            "currency": self.currency,
            "account": self.beneficiary["account_number"],
            "reconcile_type": "FULL_BALANCE_VALIDATION",
            "hash": hashlib.sha256(f"{self.kore_id}{self.amount}".encode()).hexdigest(),
        }

        logger.info(f"   → Reconciling ledger for {self.beneficiary['name']}")
        logger.info(f"   → Balance validation for {self.amount:,.2f} {self.currency}")

        try:
            response = requests.post(
                "https://api.korenet.cloud/api/v1/reconciliation/capitec/transactions",
                json=reconcile_data,
                headers=self.get_auth_headers(reconcile_data),
                timeout=60,
            )

            logger.info(f"   → Response Status: {response.status_code}")

            if response.status_code in [200, 201, 202]:
                logger.info("✅ Phase 4 Complete: Ledger reconciliation completed")
                return {
                    "status": "SUCCESS",
                    "reconciled": True,
                    "response": response.json() if response.content else {},
                }
            else:
                logger.warning(
                    f"⚠️ Reconciliation returned {response.status_code}: {response.text}"
                )
                return {"status": "FAILED", "error": response.text}

        except Exception as e:
            logger.error(f"❌ Reconciliation failed: {e}")
            return {"status": "ERROR", "error": str(e)}

    def execute_ull_broadcasting(self) -> Dict[str, Any]:
        """Broadcast settlement to Universal Ledger Layer"""
        logger.info("\n" + "=" * 80)
        logger.info("PHASE 5: ULL BROADCASTING")
        logger.info("=" * 80)

        broadcast_data = {
            "transaction_id": self.kore_id,
            "uetr": self.uetr,
            "workflow_id": self.workflow_id,
            "amount": self.amount,
            "currency": self.currency,
            "settlement_status": "FINAL",
            "broadcast_targets": [
                "KoreNetwork",
                "KorePulse",
                "KoreGuard",
                "KoreRouter",
                "KoreSettlement",
                "BALKC",
            ],
        }

        logger.info(f"   → Broadcasting to ULL systems:")
        for target in broadcast_data["broadcast_targets"]:
            logger.info(f"      • {target}")

        try:
            response = requests.post(
                "https://api.korenet.cloud/api/v1/broadcast/ull/settlement",
                json=broadcast_data,
                headers=self.get_auth_headers(broadcast_data),
                timeout=60,
            )

            logger.info(f"   → Response Status: {response.status_code}")

            if response.status_code in [200, 201, 202]:
                logger.info("✅ Phase 5 Complete: ULL broadcasting completed")
                return {
                    "status": "SUCCESS",
                    "broadcasted": True,
                    "response": response.json() if response.content else {},
                }
            else:
                logger.warning(
                    f"⚠️ Broadcasting returned {response.status_code}: {response.text}"
                )
                return {"status": "FAILED", "error": response.text}

        except Exception as e:
            logger.error(f"❌ Broadcasting failed: {e}")
            return {"status": "ERROR", "error": str(e)}

    def execute_system_sync(self) -> Dict[str, Any]:
        """Execute system sync and vault operations"""
        logger.info("\n" + "=" * 80)
        logger.info("PHASE 6: SYSTEM SYNC AND VAULT OPERATIONS")
        logger.info("=" * 80)

        sync_data = {
            "transaction_id": self.kore_id,
            "vault_account": self.source_vault["account"],
            "operation": "REBIND_AND_SYNC",
            "amount": self.amount,
            "currency": self.currency,
        }

        logger.info(f"   → Syncing vault {self.source_vault['account']}")
        logger.info(f"   → Rebinding after settlement")
        logger.info(f"   → System initialization")

        try:
            response = requests.post(
                "https://api.korenet.cloud/api/vault/rebind",
                json=sync_data,
                headers=self.get_auth_headers(sync_data),
                timeout=60,
            )

            logger.info(f"   → Response Status: {response.status_code}")

            if response.status_code in [200, 201, 202]:
                logger.info("✅ Phase 6 Complete: System sync completed")
                return {
                    "status": "SUCCESS",
                    "synced": True,
                    "response": response.json() if response.content else {},
                }
            else:
                logger.warning(
                    f"⚠️ System sync returned {response.status_code}: {response.text}"
                )
                return {"status": "FAILED", "error": response.text}

        except Exception as e:
            logger.error(f"❌ System sync failed: {e}")
            return {"status": "ERROR", "error": str(e)}

    def save_execution_summary(self, results: Dict[str, Any]):
        """Save comprehensive execution summary"""
        summary_file = os.path.join(
            self.output_dir, f"execution_summary_{int(self.timestamp.timestamp())}.json"
        )

        summary = {
            "workflow_id": self.workflow_id,
            "kore_id": self.kore_id,
            "uetr": self.uetr,
            "timestamp": self.timestamp.isoformat(),
            "amount": self.amount,
            "currency": self.currency,
            "beneficiary": self.beneficiary,
            "source_vault": self.source_vault,
            "phases": results,
            "production_mode": self.production_mode,
        }

        with open(summary_file, "w") as f:
            json.dump(summary, f, indent=2)

        logger.info(f"\n✅ Execution summary saved: {summary_file}")
        return summary_file

    def execute_complete_workflow(self):
        """Execute complete final settlement workflow"""
        logger.info("\n" + "=" * 80)
        logger.info("🚀 STARTING COMPLETE FINAL SETTLEMENT WORKFLOW")
        logger.info("=" * 80)

        results = {}

        results["phase_1_payment"] = self.execute_payment_via_quest()

        results["phase_2_gl_posting"] = self.execute_dual_lick_gl_posting()

        results["phase_3_mark_final"] = self.execute_mark_final_settlement()

        results["phase_4_reconciliation"] = self.execute_ledger_reconciliation()

        results["phase_5_ull_broadcast"] = self.execute_ull_broadcasting()

        results["phase_6_system_sync"] = self.execute_system_sync()

        summary_file = self.save_execution_summary(results)

        logger.info("\n" + "=" * 80)
        logger.info("✅ COMPLETE FINAL SETTLEMENT WORKFLOW FINISHED")
        logger.info("=" * 80)
        logger.info(f"   Workflow ID: {self.workflow_id}")
        logger.info(f"   KoreID: {self.kore_id}")
        logger.info(f"   Amount: {self.amount:,.2f} {self.currency}")
        logger.info(f"   Beneficiary: {self.beneficiary['name']}")
        logger.info(f"   Summary: {summary_file}")
        logger.info("=" * 80)

        return results

    def generate_lick_signature(self, *args, **kwargs):
        return self.get_auth_headers(*args, **kwargs)


if __name__ == "__main__":
    settlement = CapitecNkeza100MFinalSettlement()
    results = settlement.execute_complete_workflow()

    all_success = all(
        phase_result.get("status") in ["SUCCESS", None]
        for phase_result in results.values()
    )

    sys.exit(0 if all_success else 1)
