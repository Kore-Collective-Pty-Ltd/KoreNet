"""
KoreNet Reconciliation Engine
Transaction reconciliation and confirmation.
"""

import hashlib
import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List

logger = logging.getLogger("KoreNet.ReconciliationEngine")


class ReconciliationEngine:
    """
    Reconciliation Engine - confirms transaction integrity.

    Validates that debit and credit entries balance across all ledger
    layers and generates a reconciliation proof.
    """

    def __init__(self) -> None:
        self._reconciliations: List[Dict[str, Any]] = []
        logger.info("ReconciliationEngine initialized")

    def reconcile_transaction(
        self,
        kore_id: str,
        uetr: str,
        ledger_entries: List[Dict[str, Any]],
        settlement: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Reconcile a transaction's ledger entries against its settlement record.
        """
        recon_id = f"REC-{uuid.uuid4()}"
        now = datetime.now(timezone.utc).isoformat()

        # Sum debits and credits
        total_debits = sum(
            e["amount"] for e in ledger_entries if e["entry_type"] == "DEBIT"
        )
        total_credits = sum(
            e["amount"] for e in ledger_entries if e["entry_type"] == "CREDIT"
        )

        settlement_amount = settlement.get("amount", 0)
        balanced = abs(total_debits - total_credits) < 0.01
        matches_settlement = abs(total_debits - settlement_amount) < 0.01

        # Generate reconciliation proof
        proof_payload = json.dumps(
            {
                "recon_id": recon_id,
                "kore_id": kore_id,
                "uetr": uetr,
                "total_debits": total_debits,
                "total_credits": total_credits,
                "settlement_amount": settlement_amount,
                "balanced": balanced,
                "timestamp": now,
            },
            sort_keys=True,
        )
        proof_hash = hashlib.sha256(proof_payload.encode()).hexdigest()

        status = "RECONCILIATION_CONFIRMED" if (balanced and matches_settlement) else "RECONCILIATION_FAILED"

        result = {
            "recon_id": recon_id,
            "kore_id": kore_id,
            "uetr": uetr,
            "total_debits": round(total_debits, 2),
            "total_credits": round(total_credits, 2),
            "settlement_amount": round(settlement_amount, 2),
            "balanced": balanced,
            "matches_settlement": matches_settlement,
            "proof_hash": proof_hash,
            "status": status,
            "entry_count": len(ledger_entries),
            "timestamp": now,
        }

        self._reconciliations.append(result)
        logger.info(
            "Reconciliation %s for %s: %s (balanced=%s, matches=%s)",
            recon_id, kore_id, status, balanced, matches_settlement,
        )
        return result

    def to_dict(self) -> Dict[str, Any]:
        total = len(self._reconciliations)
        confirmed = sum(
            1 for r in self._reconciliations
            if r["status"] == "RECONCILIATION_CONFIRMED"
        )
        return {
            "service": "ReconciliationEngine",
            "total_reconciliations": total,
            "confirmed": confirmed,
            "failed": total - confirmed,
        }
