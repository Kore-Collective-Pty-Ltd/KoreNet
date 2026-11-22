"""KYC / AML / sanctions gate boundary (SETTLEMENT-004).

The engine never clears compliance itself — it asks an injected provider and
maps results onto spec.complianceControls.blockingStatuses. No provider =>
fail closed (KYC_INCOMPLETE blocks submission).
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Protocol

from .errors import SettlementBlocked
from .model import Party
from .spec import HandoffSpec


@dataclass
class GateResult:
    """What the compliance provider concluded about a party/case."""
    passed: bool
    status: str = ""            # one of blockingStatuses when not passed
    case_id: str = ""
    detail: str = ""


class ComplianceGate(Protocol):
    """External compliance boundary (KoreNet Compliance SA)."""
    def check_originator(self, party: Party, *,
                         context: Dict[str, Any]) -> GateResult: ...
    def check_beneficiary(self, party: Party, *,
                          context: Dict[str, Any]) -> GateResult: ...
    def screen_payment(self, instruction: Any, *,
                       context: Dict[str, Any]) -> GateResult: ...


class StaticComplianceGate:
    """Deterministic gate for tests/dev. Anything not explicitly passed is a
    block — statuses map onto spec.blockingStatuses."""

    def __init__(self,
                 originator_status: str = "VERIFIED",
                 beneficiary_status: str = "VERIFIED",
                 payment_status: str = "CLEARED"):
        self.originator_status = originator_status
        self.beneficiary_status = beneficiary_status
        self.payment_status = payment_status

    def _result(self, status: str) -> GateResult:
        ok = status in ("VERIFIED", "CLEARED")
        return GateResult(passed=ok, status="" if ok else status,
                          case_id=f"CASE-{status}", detail=f"compliance {status}")

    def check_originator(self, party: Party, *, context: Dict[str, Any]) -> GateResult:
        return self._result(self.originator_status)

    def check_beneficiary(self, party: Party, *, context: Dict[str, Any]) -> GateResult:
        return self._result(self.beneficiary_status)

    def screen_payment(self, instruction: Any, *, context: Dict[str, Any]) -> GateResult:
        return self._result(self.payment_status)


def enforce_gate(spec: HandoffSpec, result: GateResult, *,
                 correlation_id: str = "", payment_id: str = "",
                 settlement_root_id: str = "") -> None:
    """Raise SettlementBlocked when the gate result maps to a blocking status."""
    if result.passed:
        return
    status = result.status or "KYC_INCOMPLETE"
    blocked = status in spec.blocking_statuses or status not in ("VERIFIED", "CLEARED")
    if blocked:
        raise SettlementBlocked(
            status, status,
            f"compliance block: {status} — {result.detail}",
            category="COMPLIANCE", severity="CRITICAL"
            if "SANCTIONS" in status else "HIGH",
            correlation_id=correlation_id, payment_id=payment_id,
            settlement_root_id=settlement_root_id)
