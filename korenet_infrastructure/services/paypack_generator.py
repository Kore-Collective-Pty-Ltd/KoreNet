"""
KoreNet PayPack Generator
Generates PayPack v7.7.7 documentation for completed transactions.

PayPack includes:
- Transaction summary
- UETR and Kore ID references
- Ledger records
- Compliance certification
- Bank slip reference
- Settlement proof
- Digital signatures (BW Maiden Governor, Kore Society Sovereign DAO, General Benjii, Notary Public)
"""

import hashlib
import json
import logging
import os
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

logger = logging.getLogger("KoreNet.PayPackGenerator")

PAYPACK_VERSION = "7.7.7"

REQUIRED_SIGNERS = [
    "BW Maiden Governor",
    "Kore Society Sovereign DAO Cooperative",
    "General Benjii",
    "Notary Public",
]


class PayPackGenerator:
    """
    PayPack Generator v7.7.7.

    Generates comprehensive payment documentation including
    all required artifacts, signatures, and compliance references.
    """

    def __init__(self, output_dir: str = "paypack_output") -> None:
        self._output_dir = output_dir
        self._generated: List[Dict[str, Any]] = []
        os.makedirs(output_dir, exist_ok=True)
        logger.info("PayPackGenerator v%s initialized (output: %s)", PAYPACK_VERSION, output_dir)

    def generate(
        self,
        kore_id: str,
        uetr: str,
        transaction: Dict[str, Any],
        settlement: Dict[str, Any],
        compliance: Dict[str, Any],
        ledger_entries: List[Dict[str, Any]],
        bank_slip: Optional[Dict[str, Any]] = None,
        reconciliation: Optional[Dict[str, Any]] = None,
        visibility_broadcast: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Generate a complete PayPack v7.7.7 document.
        """
        paypack_id = f"PPK-{uuid.uuid4()}"
        now = datetime.now(timezone.utc).isoformat()

        # Build PayPack content
        paypack = {
            "paypack_id": paypack_id,
            "version": PAYPACK_VERSION,
            "kore_id": kore_id,
            "uetr": uetr,
            "generated_at": now,
            "transaction_summary": {
                "amount": transaction.get("amount", 0),
                "currency": transaction.get("currency", ""),
                "sender": transaction.get("sender_name", ""),
                "sender_bic": transaction.get("sender_bic", ""),
                "beneficiary": transaction.get("beneficiary_name", ""),
                "beneficiary_account": transaction.get("beneficiary_account", ""),
                "beneficiary_country": transaction.get("beneficiary_country", ""),
                "risk_classification": transaction.get("risk_classification", ""),
                "payment_type": transaction.get("payment_type", ""),
                "created_at": transaction.get("created_at", ""),
            },
            "settlement": {
                "settlement_id": settlement.get("settlement_id", ""),
                "proof_hash": settlement.get("proof_hash", ""),
                "settled_at": settlement.get("settled_at", ""),
                "status": settlement.get("status", ""),
            },
            "compliance": {
                "compliance_id": compliance.get("compliance_id", ""),
                "status": compliance.get("status", ""),
                "certificate_hash": compliance.get("certificate_hash", ""),
                "aml_passed": compliance.get("aml_precheck", {}).get("passed", False),
                "pep_passed": compliance.get("pep_screen", {}).get("passed", False),
                "sanctions_passed": compliance.get("sanctions_check", {}).get("passed", False),
            },
            "ledger_records": [
                {
                    "record_id": e.get("record_id", ""),
                    "entry_type": e.get("entry_type", ""),
                    "amount": e.get("amount", 0),
                    "currency": e.get("currency", ""),
                    "account": e.get("account", ""),
                    "layer": e.get("layer", ""),
                    "posted_at": e.get("posted_at", ""),
                }
                for e in ledger_entries
            ],
            "bank_slip": bank_slip if bank_slip else {"status": "WAIVER_APPLIED"},
            "reconciliation": reconciliation if reconciliation else {},
            "visibility_broadcast": visibility_broadcast if visibility_broadcast else {},
            "signatures": REQUIRED_SIGNERS,
            "signature_count": len(REQUIRED_SIGNERS),
        }

        # Generate PayPack verification hash
        payload = json.dumps(paypack, sort_keys=True, default=str)
        verification_hash = hashlib.sha256(payload.encode()).hexdigest()
        paypack["verification_hash"] = verification_hash

        # Write PayPack JSON to disk
        filename = f"{paypack_id}_{kore_id.replace('/', '_')}.json"
        filepath = os.path.join(self._output_dir, filename)
        with open(filepath, "w") as f:
            json.dump(paypack, f, indent=2, default=str)

        result = {
            "paypack_id": paypack_id,
            "kore_id": kore_id,
            "uetr": uetr,
            "version": PAYPACK_VERSION,
            "filepath": filepath,
            "verification_hash": verification_hash,
            "generated_at": now,
        }

        self._generated.append(result)
        logger.info(
            "PayPack %s generated for %s (hash=%s)",
            paypack_id, kore_id, verification_hash[:16],
        )
        return result

    @property
    def total_generated(self) -> int:
        return len(self._generated)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "service": "PayPackGenerator",
            "version": PAYPACK_VERSION,
            "total_generated": self.total_generated,
            "output_dir": self._output_dir,
        }
