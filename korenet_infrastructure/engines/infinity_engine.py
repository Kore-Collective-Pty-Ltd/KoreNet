"""
Infinity Pre-Settlement Engine
Continuous readiness validation before settlement release.

Checks:
- Liquidity availability
- Corridor readiness
- Rail availability
- Nostro sufficiency
- Prefunding status

Outputs: INFINITY_READY | INFINITY_BLOCKED | INFINITY_DEGRADED
"""

import logging
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Dict, List, Optional

logger = logging.getLogger("KoreNet.InfinityEngine")


class InfinityStatus(str, Enum):
    READY = "INFINITY_READY"
    BLOCKED = "INFINITY_BLOCKED"
    DEGRADED = "INFINITY_DEGRADED"


class InfinityCheckResult:
    """Result of a single readiness check."""

    __slots__ = ("check_name", "passed", "detail", "timestamp")

    def __init__(self, check_name: str, passed: bool, detail: str = "") -> None:
        self.check_name = check_name
        self.passed = passed
        self.detail = detail
        self.timestamp = datetime.now(timezone.utc).isoformat()

    def to_dict(self) -> Dict[str, Any]:
        return {
            "check_name": self.check_name,
            "passed": self.passed,
            "detail": self.detail,
            "timestamp": self.timestamp,
        }


class InfinityEngine:
    """
    Infinity Pre-Settlement Engine.

    Performs continuous readiness validation across five dimensions
    before authorising a payment for settlement.
    """

    def __init__(self, prefunding_enabled: Optional[bool] = None) -> None:
        self._check_history: List[Dict[str, Any]] = []
        if prefunding_enabled is None:
            import os
            prefunding_enabled = os.environ.get(
                "KORENET_INFINITY_PREFUNDING_ENABLED", "true"
            ).strip().lower() not in {"false", "0", "no", "off", "disabled"}
        self._prefunding_enabled = prefunding_enabled
        logger.info(
            "InfinityEngine initialized (prefunding check %s)",
            "enabled" if prefunding_enabled else "DISABLED by flag — rails up per owner directive 2026-12-13",
        )

    def validate_readiness(
        self,
        transaction: Dict[str, Any],
        liquidity_available: bool = True,
        corridor_ready: bool = True,
        rail_available: bool = True,
        nostro_sufficient: bool = True,
        prefunding_ok: bool = True,
    ) -> Dict[str, Any]:
        """
        Run all five Infinity readiness checks.

        Returns a dict containing the overall status and individual check results.
        """
        checks: List[InfinityCheckResult] = []

        checks.append(
            InfinityCheckResult(
                "liquidity_availability",
                liquidity_available,
                "Sufficient liquidity" if liquidity_available else "Liquidity shortfall detected",
            )
        )
        checks.append(
            InfinityCheckResult(
                "corridor_readiness",
                corridor_ready,
                "Corridor open" if corridor_ready else "Corridor unavailable or restricted",
            )
        )
        checks.append(
            InfinityCheckResult(
                "rail_availability",
                rail_available,
                "Payment rail online" if rail_available else "Payment rail offline or degraded",
            )
        )
        checks.append(
            InfinityCheckResult(
                "nostro_sufficiency",
                nostro_sufficient,
                "Nostro balance adequate" if nostro_sufficient else "Nostro balance insufficient",
            )
        )
        if self._prefunding_enabled:
            checks.append(
                InfinityCheckResult(
                    "prefunding_status",
                    prefunding_ok,
                    "Prefunding confirmed" if prefunding_ok else "Prefunding not confirmed",
                )
            )
        else:
            checks.append(
                InfinityCheckResult(
                    "prefunding_status",
                    True,
                    "Prefunding check disabled by flag (owner directive 2026-12-13 — rails up); not evaluated",
                )
            )

        all_passed = all(c.passed for c in checks)
        any_passed = any(c.passed for c in checks)

        if all_passed:
            status = InfinityStatus.READY
        elif any_passed:
            status = InfinityStatus.DEGRADED
        else:
            status = InfinityStatus.BLOCKED

        result = {
            "status": status.value,
            "kore_id": transaction.get("kore_id", ""),
            "uetr": transaction.get("uetr", ""),
            "checks": [c.to_dict() for c in checks],
            "passed_count": sum(1 for c in checks if c.passed),
            "total_checks": len(checks),
            "timestamp": datetime.now(timezone.utc).isoformat(),
        }

        self._check_history.append(result)
        logger.info(
            "Infinity validation for %s: %s (%d/%d passed)",
            transaction.get("kore_id", "unknown"),
            status.value,
            result["passed_count"],
            result["total_checks"],
        )
        return result

    @property
    def check_history(self) -> List[Dict[str, Any]]:
        return list(self._check_history)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "engine": "InfinityPreSettlement",
            "total_validations": len(self._check_history),
            "statuses": {
                "READY": sum(1 for h in self._check_history if h["status"] == InfinityStatus.READY.value),
                "BLOCKED": sum(1 for h in self._check_history if h["status"] == InfinityStatus.BLOCKED.value),
                "DEGRADED": sum(1 for h in self._check_history if h["status"] == InfinityStatus.DEGRADED.value),
            },
        }
