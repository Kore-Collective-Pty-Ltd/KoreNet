# W17-TRUTH: asserted payment/settlement statuses in operator/report
# output relabelled UNVERIFIED / NOT_* / UNCONFIRMED / NOT_POSTED — this
# surface holds no rail/ledger/bank evidence. truthNote: read/report
# surface; status fields emitted here are claims, not evidence, unless
# explicitly evidenced upstream.
"""
KoreNet Atomic Settlement Engine
Executes atomic (all-or-nothing) settlement of payments.
"""

import uuid
import hashlib
import json
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

logger = logging.getLogger("KoreNet.AtomicSettlement")


class AtomicSettlementEngine:
    """
    Atomic Settlement Engine.

    Ensures that debit and credit are posted together or not at all.
    Settlement is recorded with a cryptographic proof hash.
    """

    def __init__(self) -> None:
        self._settlements: List[Dict[str, Any]] = []
        logger.info("AtomicSettlementEngine initialized")

    def execute_settlement(
        self,
        kore_id: str,
        uetr: str,
        debit_account: str,
        credit_account: str,
        amount: float,
        currency: str,
    ) -> Dict[str, Any]:
        """
        Execute an atomic settlement.

        Returns settlement record including debit, credit, and proof hash.
        """
        settlement_id = f"STL-{uuid.uuid4()}"
        now = datetime.now(timezone.utc).isoformat()

        debit_record = {
            "record_id": f"DR-{uuid.uuid4()}",
            "kore_id": kore_id,
            "uetr": uetr,
            "entry_type": "DEBIT",
            "amount": amount,
            "currency": currency,
            "account": debit_account,
            "posted_at": now,
            "status": "NOT_POSTED",
        }

        credit_record = {
            "record_id": f"CR-{uuid.uuid4()}",
            "kore_id": kore_id,
            "uetr": uetr,
            "entry_type": "CREDIT",
            "amount": amount,
            "currency": currency,
            "account": credit_account,
            "posted_at": now,
            "status": "NOT_POSTED",
        }

        # Generate proof hash linking debit and credit atomically
        proof_payload = json.dumps(
            {
                "settlement_id": settlement_id,
                "kore_id": kore_id,
                "uetr": uetr,
                "debit": debit_record["record_id"],
                "credit": credit_record["record_id"],
                "amount": amount,
                "currency": currency,
                "timestamp": now,
            },
            sort_keys=True,
        )
        proof_hash = hashlib.sha256(proof_payload.encode()).hexdigest()

        settlement = {
            "settlement_id": settlement_id,
            "kore_id": kore_id,
            "uetr": uetr,
            "debit": debit_record,
            "credit": credit_record,
            "amount": amount,
            "currency": currency,
            "proof_hash": proof_hash,
            "settled_at": now,
            "status": "UNCONFIRMED",
        }

        self._settlements.append(settlement)
        logger.info(
            "Atomic settlement %s executed for %s (proof=%s)",
            settlement_id,
            kore_id,
            proof_hash[:16],
        )
        return settlement

    def find_by_kore_id(self, kore_id: str) -> Optional[Dict[str, Any]]:
        for stl in self._settlements:
            if stl["kore_id"] == kore_id:
                return stl
        return None

    def find_by_uetr(self, uetr: str) -> Optional[Dict[str, Any]]:
        for stl in self._settlements:
            if stl["uetr"] == uetr:
                return stl
        return None

    @property
    def total_settlements(self) -> int:
        return len(self._settlements)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "engine": "AtomicSettlement",
            "total_settlements": self.total_settlements,
        }
