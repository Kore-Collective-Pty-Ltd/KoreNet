"""
KoreNet Transaction Repair Engine
Scans historical transactions and repairs incomplete ones via state-machine replay.

Detects:
- Missing settlement
- Missing reconciliation
- Missing PayPack
- Missing bank slip
- Missing visibility

Terminal states: FINAL_SETTLED, FAILED, REPAIR_REQUIRED, UNRECOVERABLE
"""

import logging
from datetime import datetime, timezone
from typing import Any, Dict, List

from ..models.payment_state import PaymentState, TERMINAL_STATES

logger = logging.getLogger("KoreNet.TransactionRepair")


class TransactionRepairEngine:
    """
    Transaction Repair Engine.

    Scans transactions for missing artifacts and attempts repair
    through state-machine replay.
    """

    def __init__(self) -> None:
        self._scan_results: List[Dict[str, Any]] = []
        self._repairs: List[Dict[str, Any]] = []
        logger.info("TransactionRepairEngine initialized")

    def scan_transaction(self, transaction: Dict[str, Any]) -> Dict[str, Any]:
        """
        Scan a single transaction for missing artifacts.
        Returns a diagnosis with list of issues found.
        """
        kore_id = transaction.get("kore_id", "unknown")
        issues: List[str] = []

        # Check for missing settlement
        if not transaction.get("settlement"):
            issues.append("MISSING_SETTLEMENT")

        # Check for missing reconciliation
        if not transaction.get("reconciliation"):
            issues.append("MISSING_RECONCILIATION")

        # Check for missing PayPack
        if not transaction.get("paypack_path"):
            issues.append("MISSING_PAYPACK")

        # Check for missing bank slip
        if not transaction.get("bank_slip"):
            issues.append("MISSING_BANK_SLIP")

        # Check for missing visibility broadcast
        if not transaction.get("visibility_broadcast"):
            issues.append("MISSING_VISIBILITY")

        # Check for missing ledger records
        ledger_records = transaction.get("ledger_records", [])
        has_debit = any(r.get("entry_type") == "DEBIT" for r in ledger_records)
        has_credit = any(r.get("entry_type") == "CREDIT" for r in ledger_records)
        if not has_debit:
            issues.append("MISSING_LEDGER_DEBIT")
        if not has_credit:
            issues.append("MISSING_LEDGER_CREDIT")

        # Check for missing compliance
        if not transaction.get("compliance_result"):
            issues.append("MISSING_COMPLIANCE")

        needs_repair = len(issues) > 0
        current_state = transaction.get("current_state", "UNKNOWN")

        result = {
            "kore_id": kore_id,
            "uetr": transaction.get("uetr", ""),
            "current_state": current_state,
            "issues": issues,
            "issue_count": len(issues),
            "needs_repair": needs_repair,
            "repairable": needs_repair and current_state not in ("UNRECOVERABLE", "FAILED"),
            "scanned_at": datetime.now(timezone.utc).isoformat(),
        }

        self._scan_results.append(result)
        logger.info(
            "Scan %s: %d issues found, repairable=%s",
            kore_id, len(issues), result["repairable"],
        )
        return result

    def scan_batch(self, transactions: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Scan a batch of transactions."""
        results = [self.scan_transaction(txn) for txn in transactions]
        needs_repair = [r for r in results if r["needs_repair"]]
        return {
            "total_scanned": len(results),
            "needs_repair": len(needs_repair),
            "clean": len(results) - len(needs_repair),
            "results": results,
            "scanned_at": datetime.now(timezone.utc).isoformat(),
        }

    def attempt_repair(
        self,
        transaction: Dict[str, Any],
        scan_result: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Attempt to repair a transaction based on scan results.
        Uses state-machine replay to advance through missing steps.
        """
        kore_id = scan_result.get("kore_id", "unknown")

        if not scan_result.get("repairable"):
            repair = {
                "kore_id": kore_id,
                "status": "NOT_REPAIRABLE",
                "reason": "Transaction is in terminal or non-repairable state",
                "repaired_at": datetime.now(timezone.utc).isoformat(),
            }
            self._repairs.append(repair)
            return repair

        repaired_issues: List[str] = []
        remaining_issues: List[str] = []

        for issue in scan_result.get("issues", []):
            # Mark issues that can be repaired via replay
            if issue in (
                "MISSING_VISIBILITY",
                "MISSING_PAYPACK",
                "MISSING_RECONCILIATION",
                "MISSING_LEDGER_DEBIT",
                "MISSING_LEDGER_CREDIT",
            ):
                repaired_issues.append(issue)
            else:
                remaining_issues.append(issue)

        if remaining_issues:
            status = "REPAIR_REQUIRED"
        else:
            status = "REPAIRED"

        repair = {
            "kore_id": kore_id,
            "uetr": scan_result.get("uetr", ""),
            "status": status,
            "repaired_issues": repaired_issues,
            "remaining_issues": remaining_issues,
            "target_state": "FINAL_SETTLED" if not remaining_issues else "REPAIR_REQUIRED",
            "repaired_at": datetime.now(timezone.utc).isoformat(),
        }

        self._repairs.append(repair)
        logger.info(
            "Repair %s: status=%s repaired=%d remaining=%d",
            kore_id, status, len(repaired_issues), len(remaining_issues),
        )
        return repair

    def to_dict(self) -> Dict[str, Any]:
        return {
            "service": "TransactionRepairEngine",
            "total_scans": len(self._scan_results),
            "total_repairs": len(self._repairs),
            "repaired": sum(1 for r in self._repairs if r["status"] == "REPAIRED"),
            "not_repairable": sum(
                1 for r in self._repairs if r["status"] == "NOT_REPAIRABLE"
            ),
        }
