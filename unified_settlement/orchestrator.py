"""UnifiedSettlementOrchestrator — drives the engine end-to-end.

Orchestration is automatic per the spec (automaticSettlementOrchestration:
true); *declaration* of settlement is never automatic — SUBMIT only runs for
a live-fire-activated actor and still requires maker-checker authorization,
verified routes, external authenticated evidence and ledger reconciliation.

Payment services adopt this orchestrator as an option: calling
``orchestrate(...)`` runs the governed pipeline; the legacy path remains the
fallback when UNIFIED_SETTLEMENT_ENABLED is off.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from .engine import (SettlementInstruction, SettlementResult,
                     UnifiedSettlementEngine)


@dataclass
class OrchestrationReport:
    payment_id: str
    state: str
    steps: List[Dict[str, Any]] = field(default_factory=list)
    settled: bool = False
    blocked_rule: str = ""
    error_code: str = ""
    route: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "payment_id": self.payment_id,
            "state": self.state,
            "steps": self.steps,
            "settled": self.settled,
            "blocked_rule": self.blocked_rule,
            "error_code": self.error_code,
            "route": self.route,
        }


class UnifiedSettlementOrchestrator:
    """Settlement orchestrator wrapping UnifiedSettlementEngine."""

    def __init__(self, engine: UnifiedSettlementEngine):
        self.engine = engine

    def orchestrate(self, instruction: SettlementInstruction, *,
                    maker: Optional[str] = None,
                    checker: Optional[str] = None,
                    actor: Optional[str] = None,
                    submit: bool = False,
                    bridge_id: Optional[str] = None) -> OrchestrationReport:
        """Run the governed pipeline up to the point the spec permits.

        - Always runs: ingest, beneficiary verification, compliance,
          verified route selection.
        - Runs authorization when maker+checker are supplied.
        - Runs submit only when ``submit=True`` AND the actor is live-fire
          activated (BENJII_PRIME / KORENET_PRIME / HARDKORE_TEAM per
          scope.liveFireActivation). automaticSubmission stays false — the
          caller must explicitly opt in.
        """
        pid = instruction.payment_id
        report = OrchestrationReport(payment_id=pid, state="RECEIVED")

        def _step(name: str, res: SettlementResult) -> bool:
            report.steps.append({"step": name, "state": res.state,
                                 "detail": res.detail,
                                 "error_code": res.error_code})
            report.state = res.state
            return res.state not in ("REVIEW", "BLOCKED")

        if not _step("ingest", self.engine.ingest(instruction)):
            return self._finalize(report)
        if not _step("verify_beneficiary", self.engine.verify_beneficiary(pid)):
            return self._finalize(report)
        if not _step("approve_compliance", self.engine.approve_compliance(pid)):
            return self._finalize(report)
        route_res = self.engine.select_route(pid, bridge_id=bridge_id)
        if route_res.route is not None:
            report.route = {"route_type": route_res.route.route_type,
                            "network": route_res.route.network_id,
                            "root": route_res.route.root_reference}
        if not _step("select_route", route_res):
            return self._finalize(report)
        if maker and checker:
            if not _step("authorize", self.engine.request_authorization(
                    pid, maker=maker, checker=checker)):
                return self._finalize(report)
        if submit:
            if not _step("submit", self.engine.submit(pid, actor=actor)):
                return self._finalize(report)
        return self._finalize(report)

    def _finalize(self, report: OrchestrationReport) -> OrchestrationReport:
        last_err = self.engine.error_router.emitted[-1] if self.engine.error_router.emitted else None
        if report.state in ("REVIEW", "BLOCKED") and last_err is not None:
            report.blocked_rule = last_err.rule
            report.error_code = last_err.error_code
        report.settled = report.state == "SETTLED"
        return report
