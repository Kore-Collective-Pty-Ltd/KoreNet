"""Fail-closed evaluation engine for the KoreNet Gate Control System.

Design rule: the engine never widens authority. Hard preconditions declared by
policy — confirmation phrase, PNR arming, risk and amount ceilings — are
enforced regardless of the gate's mode. Setting a gate to ``OPEN`` relaxes the
*approval mechanism*, never the non-removable caps.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Callable, Iterable, Mapping, Sequence

from .models import (
    Approval,
    GateDecision,
    GateMode,
    GateRequest,
    GateResult,
    GateType,
    Reason,
    Verdict,
    aggregate_verdicts,
)
from .policy import GatePolicy, GatePolicySet, default_policy_set

CONFIRMATION_PHRASE_TEMPLATE = "CONFIRM RUNBOOK EXECUTION: {runbook_id}"

EmitFn = Callable[[Mapping[str, Any]], None]


def expected_confirmation_phrase(runbook_id: str) -> str:
    """Render the exact confirmation phrase for a runbook."""
    return CONFIRMATION_PHRASE_TEMPLATE.format(runbook_id=runbook_id)


def _add(reasons: list[Reason], reason: Reason) -> list[Reason]:
    if reason not in reasons:
        reasons.append(reason)
    return reasons


def _deny(
    gate: GateType,
    policy: GatePolicy | None,
    reason: Reason,
    detail: Mapping[str, Any] | None = None,
) -> GateResult:
    return GateResult(
        gate=gate,
        mode=policy.mode if policy else None,
        verdict=Verdict.DENY,
        reasons=(reason,),
        detail=dict(detail or {}),
    )


def _approval_detail(reason: Reason, approval: Approval) -> dict[str, Any]:
    return {"reason": reason.value, "approverId": approval.approver_id}


class GateControlEngine:
    """Evaluates gate requests against a policy set."""

    def __init__(
        self,
        policies: GatePolicySet | None = None,
        emit: EmitFn | None = None,
        clock: Callable[[], datetime] | None = None,
    ) -> None:
        self._policies = policies if policies is not None else default_policy_set()
        self._emit_fn = emit
        self._clock = clock

    @property
    def policies(self) -> GatePolicySet:
        return self._policies

    def _now(self) -> datetime:
        return self._clock() if self._clock else datetime.now(timezone.utc)

    def evaluate(self, request: GateRequest) -> GateDecision:
        """Evaluate every gate in the request and aggregate fail-closed."""
        results = tuple(self._evaluate_gate(gate, request) for gate in request.gates)
        decision = GateDecision(
            verdict=aggregate_verdicts(r.verdict for r in results),
            action=request.action,
            correlation_id=request.correlation_id,
            requester_id=request.requester_id,
            results=results,
            tenant_id=request.tenant_id,
        )
        self._emit(decision)
        return decision

    def _emit(self, decision: GateDecision) -> None:
        """Publish the audit event.

        An emit failure must never turn a DENY into an ALLOW, so the exception
        is contained — but it is re-raised for ALLOW decisions, where losing the
        audit trail of a permitted privileged action is itself a control
        failure.
        """
        if self._emit_fn is None:
            return
        try:
            self._emit_fn(decision.to_audit_event())
        except Exception:
            if decision.verdict is Verdict.ALLOW:
                raise

    def _evaluate_gate(self, gate: GateType, request: GateRequest) -> GateResult:
        policy = self._policies.get(gate)
        if policy is None:
            return _deny(gate, None, Reason.NO_POLICY, {"gate": gate.value})
        if not isinstance(policy.mode, GateMode):
            return _deny(gate, policy, Reason.UNKNOWN_MODE)

        # Non-removable preconditions, enforced in every mode.
        for check in (
            self._check_limits,
            self._check_confirmation_phrase,
            self._check_pnr,
        ):
            failure = check(gate, policy, request)
            if failure is not None:
                return failure

        if policy.mode is GateMode.CLOSED:
            return _deny(gate, policy, Reason.MODE_CLOSED)
        if policy.mode is GateMode.OPEN:
            return GateResult(gate, policy.mode, Verdict.ALLOW, (Reason.MODE_OPEN,))
        if policy.mode is GateMode.EMERGENCY_OVERRIDE:
            return self._evaluate_override(gate, policy, request)
        return self._evaluate_approvals(gate, policy, request)

    def _check_limits(
        self, gate: GateType, policy: GatePolicy, request: GateRequest
    ) -> GateResult | None:
        if policy.max_risk_score is not None:
            if request.risk_score is None or request.risk_score > policy.max_risk_score:
                return _deny(
                    gate,
                    policy,
                    Reason.RISK_SCORE_EXCEEDED,
                    {
                        "riskScore": request.risk_score,
                        "maxRiskScore": policy.max_risk_score,
                    },
                )
        if policy.max_amount is not None:
            if request.amount is None or request.amount > policy.max_amount:
                return _deny(
                    gate,
                    policy,
                    Reason.AMOUNT_EXCEEDED,
                    {"amount": request.amount, "maxAmount": policy.max_amount},
                )
        return None

    def _check_confirmation_phrase(
        self, gate: GateType, policy: GatePolicy, request: GateRequest
    ) -> GateResult | None:
        if not policy.require_confirmation_phrase:
            return None
        if not request.runbook_id:
            return _deny(
                gate, policy, Reason.CONFIRMATION_PHRASE_MISSING, {"runbookId": None}
            )
        if not request.confirmation_phrase:
            return _deny(
                gate,
                policy,
                Reason.CONFIRMATION_PHRASE_MISSING,
                {"runbookId": request.runbook_id},
            )
        expected = expected_confirmation_phrase(request.runbook_id)
        if request.confirmation_phrase != expected:
            # The supplied phrase is deliberately not echoed back.
            return _deny(
                gate,
                policy,
                Reason.CONFIRMATION_PHRASE_MISMATCH,
                {"expected": expected},
            )
        return None

    def _check_pnr(
        self, gate: GateType, policy: GatePolicy, request: GateRequest
    ) -> GateResult | None:
        if not policy.require_pnr_armed:
            return None
        pnr = request.pnr
        if pnr is None or not pnr.reachable:
            return _deny(gate, policy, Reason.PNR_UNAVAILABLE)
        if pnr.kill_switch_armed:
            return _deny(gate, policy, Reason.PNR_KILL_SWITCH_ARMED)
        if not pnr.is_armed():
            return _deny(gate, policy, Reason.PNR_NOT_ARMED, {"state": pnr.state})
        return None

    def _evaluate_override(
        self, gate: GateType, policy: GatePolicy, request: GateRequest
    ) -> GateResult:
        if not policy.override_allowed:
            return _deny(gate, policy, Reason.OVERRIDE_FORBIDDEN)
        override = request.override
        if override is None:
            return _deny(gate, policy, Reason.OVERRIDE_MISSING)
        if not policy.override_principal_authorised(override.principal_id):
            return _deny(
                gate,
                policy,
                Reason.OVERRIDE_PRINCIPAL_NOT_AUTHORISED,
                {"principalId": override.principal_id},
            )
        if override.is_expired(self._now()):
            return _deny(gate, policy, Reason.OVERRIDE_EXPIRED)
        if len(override.justification.strip()) < policy.min_justification_chars:
            return _deny(
                gate,
                policy,
                Reason.OVERRIDE_JUSTIFICATION_TOO_SHORT,
                {"minChars": policy.min_justification_chars},
            )
        return GateResult(
            gate,
            policy.mode,
            Verdict.ALLOW,
            (Reason.OVERRIDE_ACCEPTED,),
            {"principalId": override.principal_id, "ticketRef": override.ticket_ref},
        )

    def _evaluate_approvals(
        self, gate: GateType, policy: GatePolicy, request: GateRequest
    ) -> GateResult:
        reasons: list[Reason] = []
        rejected: list[dict[str, Any]] = []
        accepted: list[str] = []

        for approval in request.approvals:
            if approval.gate is not gate:
                continue
            if approval.approver_id in accepted:
                _add(reasons, Reason.DUPLICATE_APPROVER)
                rejected.append(_approval_detail(Reason.DUPLICATE_APPROVER, approval))
                continue
            failure = self._classify_approval(policy, request, approval)
            if failure is not None:
                _add(reasons, failure)
                rejected.append(_approval_detail(failure, approval))
                continue
            accepted.append(approval.approver_id)

        detail: dict[str, Any] = {
            "acceptedApprovals": len(accepted),
            "requiredApprovals": policy.required_approvals,
            "rejected": rejected,
        }

        if len(accepted) >= policy.required_approvals:
            return GateResult(
                gate, policy.mode, Verdict.ALLOW, (Reason.APPROVAL_SATISFIED,), detail
            )

        # Distinguish "nothing presented" from "presented but not enough".
        if not accepted and not rejected:
            _add(reasons, Reason.APPROVAL_MISSING)
        else:
            _add(reasons, Reason.APPROVAL_INSUFFICIENT)

        return GateResult(
            gate, policy.mode, Verdict.PENDING_APPROVAL, tuple(reasons), detail
        )

    def _classify_approval(
        self, policy: GatePolicy, request: GateRequest, approval: Approval
    ) -> Reason | None:
        if approval.revoked:
            return Reason.APPROVAL_REVOKED
        if approval.is_expired(self._now()):
            return Reason.APPROVAL_EXPIRED
        if not policy.approver_authorised(approval.approver_id):
            return Reason.APPROVER_NOT_AUTHORISED
        if policy.segregation_of_duties:
            # A request with no requester identity can never satisfy SoD.
            if not request.requester_id or approval.approver_id == request.requester_id:
                return Reason.SEGREGATION_OF_DUTIES
        return None


def evaluate_all(
    engine: GateControlEngine, requests: Iterable[GateRequest]
) -> tuple[GateDecision, ...]:
    """Evaluate a batch of requests, preserving order."""
    return tuple(engine.evaluate(r) for r in requests)


__all__ = [
    "CONFIRMATION_PHRASE_TEMPLATE",
    "GateControlEngine",
    "evaluate_all",
    "expected_confirmation_phrase",
]
