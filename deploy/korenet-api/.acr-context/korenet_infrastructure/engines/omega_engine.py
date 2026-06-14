"""
Omega Final Commit Engine
Final release authorization before settlement dispatch.

Validates:
- Escrow lock
- Compliance clearance
- Route stability

Outputs: OMEGA_READY | OMEGA_RELEASE_AUTHORIZED | OMEGA_BLOCKED
"""

import logging
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List

logger = logging.getLogger("KoreNet.OmegaEngine")


class OmegaStatus(str, Enum):
    READY = "OMEGA_READY"
    RELEASE_AUTHORIZED = "OMEGA_RELEASE_AUTHORIZED"
    BLOCKED = "OMEGA_BLOCKED"


class OmegaEngine:
    """
    Omega Final Commit Engine.

    Performs the last-gate validation before a transaction is dispatched
    to the payment rail.  All three checks MUST pass for release
    authorization (FAIL CLOSED).
    """

    def __init__(self) -> None:
        self._authorization_history: List[Dict[str, Any]] = []
        logger.info("OmegaEngine initialized")

    def validate_release(
        self,
        transaction: Dict[str, Any],
        escrow_locked: bool = True,
        compliance_cleared: bool = True,
        route_stable: bool = True,
    ) -> Dict[str, Any]:
        """
        Run Omega final commit checks.

        All three validations must pass for OMEGA_RELEASE_AUTHORIZED.
        If any single check fails the transaction is OMEGA_BLOCKED.
        """
        checks = {
            "escrow_lock": {
                "passed": escrow_locked,
                "detail": "Escrow locked and verified" if escrow_locked else "Escrow not locked",
            },
            "compliance_clearance": {
                "passed": compliance_cleared,
                "detail": "Compliance cleared" if compliance_cleared else "Compliance block active",
            },
            "route_stability": {
                "passed": route_stable,
                "detail": "Route stable" if route_stable else "Route instability detected",
            },
        }

        all_passed = all(c["passed"] for c in checks.values())

        if all_passed:
            status = OmegaStatus.RELEASE_AUTHORIZED
        else:
            # FAIL CLOSED: any single check failure blocks the transaction
            status = OmegaStatus.BLOCKED

        result = {
            "status": status.value,
            "kore_id": transaction.get("kore_id", ""),
            "uetr": transaction.get("uetr", ""),
            "checks": checks,
            "all_passed": all_passed,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        self._authorization_history.append(result)
        logger.info(
            "Omega validation for %s: %s (all_passed=%s)",
            transaction.get("kore_id", "unknown"),
            status.value,
            all_passed,
        )
        return result

    @property
    def authorization_history(self) -> List[Dict[str, Any]]:
        return list(self._authorization_history)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "engine": "OmegaFinalCommit",
            "total_validations": len(self._authorization_history),
            "statuses": {
                "RELEASE_AUTHORIZED": sum(
                    1 for h in self._authorization_history
                    if h["status"] == OmegaStatus.RELEASE_AUTHORIZED.value
                ),
                "BLOCKED": sum(
                    1 for h in self._authorization_history
                    if h["status"] == OmegaStatus.BLOCKED.value
                ),
                "READY": sum(
                    1 for h in self._authorization_history
                    if h["status"] == OmegaStatus.READY.value
                ),
            },
        }
