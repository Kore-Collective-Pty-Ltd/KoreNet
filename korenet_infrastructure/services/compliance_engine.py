"""
KoreNet Compliance Engine
AML pre-check, PEP screening, and sanctions checking.
FAIL CLOSED on any validation failure.
"""

import hashlib
import json
import logging
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

logger = logging.getLogger("KoreNet.ComplianceEngine")


class ComplianceEngine:
    """
    Compliance Engine performing AML, PEP, and sanctions checks.

    Every transaction MUST pass all three checks to proceed.
    FAIL CLOSED: any failure blocks the transaction.
    """

    def __init__(self) -> None:
        self._results: List[Dict[str, Any]] = []
        # Sanctions list (illustrative - in production sourced from OFAC/EU/UN lists)
        self._sanctions_entities: List[str] = []
        # PEP list (illustrative)
        self._pep_entities: List[str] = []
        logger.info("ComplianceEngine initialized (FAIL CLOSED mode)")

    def run_full_compliance(
        self,
        kore_id: str,
        uetr: str,
        sender_name: str,
        beneficiary_name: str,
        amount: float,
        currency: str,
        sender_bic: str = "",
        receiver_bic: str = "",
        beneficiary_country: str = "",
    ) -> Dict[str, Any]:
        """
        Run the complete compliance pipeline:
        1. AML pre-check
        2. PEP screening
        3. Sanctions check
        """
        compliance_id = f"CMP-{uuid.uuid4()}"
        now = datetime.now(timezone.utc).isoformat()

        aml_result = self._aml_precheck(
            sender_name, beneficiary_name, amount, currency
        )
        pep_result = self._pep_screen(sender_name, beneficiary_name)
        sanctions_result = self._sanctions_check(
            sender_name, beneficiary_name, sender_bic, receiver_bic,
            beneficiary_country,
        )

        all_passed = (
            aml_result["passed"]
            and pep_result["passed"]
            and sanctions_result["passed"]
        )

        # Determine overall status
        if all_passed:
            status = "COMPLIANCE_PASS"
        elif not sanctions_result["passed"]:
            status = "SANCTIONS_REVIEW"
        elif not pep_result["passed"]:
            status = "PEP_REVIEW"
        else:
            status = "AML_REVIEW"

        # Generate compliance certificate hash
        cert_payload = json.dumps(
            {
                "compliance_id": compliance_id,
                "kore_id": kore_id,
                "uetr": uetr,
                "aml": aml_result["passed"],
                "pep": pep_result["passed"],
                "sanctions": sanctions_result["passed"],
                "timestamp": now,
            },
            sort_keys=True,
        )
        certificate_hash = hashlib.sha256(cert_payload.encode()).hexdigest()

        result = {
            "compliance_id": compliance_id,
            "kore_id": kore_id,
            "uetr": uetr,
            "status": status,
            "all_passed": all_passed,
            "aml_precheck": aml_result,
            "pep_screen": pep_result,
            "sanctions_check": sanctions_result,
            "certificate_hash": certificate_hash,
            "timestamp": now,
        }

        self._results.append(result)
        logger.info(
            "Compliance check for %s: %s (aml=%s pep=%s sanctions=%s)",
            kore_id,
            status,
            aml_result["passed"],
            pep_result["passed"],
            sanctions_result["passed"],
        )
        return result

    def _aml_precheck(
        self,
        sender_name: str,
        beneficiary_name: str,
        amount: float,
        currency: str,
    ) -> Dict[str, Any]:
        """AML pre-check: threshold analysis and pattern detection."""
        flags: List[str] = []

        # High-value threshold check
        if amount > 1_000_000:
            flags.append("HIGH_VALUE_TRANSACTION")

        # Structuring detection (simplified)
        if 9_000 <= amount <= 10_000:
            flags.append("POTENTIAL_STRUCTURING")

        passed = len(flags) == 0 or all(
            f == "HIGH_VALUE_TRANSACTION" for f in flags
        )

        return {
            "check": "AML_PRECHECK",
            "passed": passed,
            "flags": flags,
            "risk_score": min(len(flags) * 25, 100),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    def _pep_screen(
        self, sender_name: str, beneficiary_name: str
    ) -> Dict[str, Any]:
        """Politically Exposed Person screening."""
        matches: List[str] = []

        for pep in self._pep_entities:
            pep_lower = pep.lower()
            if pep_lower in sender_name.lower() or pep_lower in beneficiary_name.lower():
                matches.append(pep)

        return {
            "check": "PEP_SCREEN",
            "passed": len(matches) == 0,
            "matches": matches,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    def _sanctions_check(
        self,
        sender_name: str,
        beneficiary_name: str,
        sender_bic: str,
        receiver_bic: str,
        beneficiary_country: str,
    ) -> Dict[str, Any]:
        """Sanctions screening against OFAC/EU/UN lists."""
        matches: List[str] = []

        for entity in self._sanctions_entities:
            entity_lower = entity.lower()
            if (
                entity_lower in sender_name.lower()
                or entity_lower in beneficiary_name.lower()
                or entity_lower in sender_bic.lower()
                or entity_lower in receiver_bic.lower()
            ):
                matches.append(entity)

        return {
            "check": "SANCTIONS_CHECK",
            "passed": len(matches) == 0,
            "matches": matches,
            "beneficiary_country": beneficiary_country,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

    def add_sanctions_entity(self, entity: str) -> None:
        """Add an entity to the sanctions watchlist."""
        self._sanctions_entities.append(entity)

    def add_pep_entity(self, entity: str) -> None:
        """Add an entity to the PEP watchlist."""
        self._pep_entities.append(entity)

    def to_dict(self) -> Dict[str, Any]:
        total = len(self._results)
        passed = sum(1 for r in self._results if r["all_passed"])
        return {
            "engine": "ComplianceEngine",
            "total_checks": total,
            "passed": passed,
            "failed": total - passed,
            "sanctions_list_size": len(self._sanctions_entities),
            "pep_list_size": len(self._pep_entities),
        }
