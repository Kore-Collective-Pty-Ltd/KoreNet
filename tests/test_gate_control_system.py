"""Tests for the KoreNet Gate Control System.

These assert the fail-closed properties directly: an unconfigured system must
deny, and no gate mode may relax a non-removable precondition.
"""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

import pytest

from korenet_infrastructure.gates import (
    Approval,
    EmergencyOverride,
    GateControlEngine,
    GateMode,
    GatePolicy,
    GatePolicySet,
    GateRequest,
    GateType,
    PnrState,
    Reason,
    Verdict,
    aggregate_verdicts,
    default_policy_set,
    expected_confirmation_phrase,
)

NOW = datetime(2026, 7, 27, 12, 0, 0, tzinfo=timezone.utc)
APPROVERS = ("alice", "bob", "carol")
OVERRIDERS = ("root",)


def engine(policies: GatePolicySet | None = None, emit=None) -> GateControlEngine:
    return GateControlEngine(
        policies if policies is not None else default_policy_set(APPROVERS, OVERRIDERS),
        emit=emit,
        clock=lambda: NOW,
    )


def approval(approver: str, gate: GateType, **kw) -> Approval:
    kw.setdefault("granted_at", NOW)
    return Approval(approver_id=approver, gate=gate, **kw)


def request(gates, **kw) -> GateRequest:
    kw.setdefault("action", "test.action")
    kw.setdefault("requester_id", "requester")
    kw.setdefault("correlation_id", "corr-1")
    return GateRequest(gates=tuple(gates), **kw)


# --------------------------------------------------------------------------
# Fail-closed baseline
# --------------------------------------------------------------------------


def test_unconfigured_policy_set_denies_everything():
    """No approvers configured means nothing can ever be approved."""
    eng = engine(default_policy_set())
    dec = eng.evaluate(
        request(
            [GateType.HUMAN_APPROVAL],
            approvals=(approval("alice", GateType.HUMAN_APPROVAL),),
        )
    )
    assert dec.verdict is Verdict.PENDING_APPROVAL
    assert Reason.APPROVER_NOT_AUTHORISED in dec.reasons


def test_empty_gate_chain_denies():
    """Passing zero gates is not the same as passing all of them."""
    assert engine().evaluate(request([])).verdict is Verdict.DENY


def test_missing_policy_denies():
    eng = engine(GatePolicySet())
    dec = eng.evaluate(request([GateType.TRADING]))
    assert dec.verdict is Verdict.DENY
    assert Reason.NO_POLICY in dec.reasons


def test_aggregate_deny_dominates_pending():
    assert (
        aggregate_verdicts([Verdict.ALLOW, Verdict.PENDING_APPROVAL, Verdict.DENY])
        is Verdict.DENY
    )
    assert (
        aggregate_verdicts([Verdict.ALLOW, Verdict.PENDING_APPROVAL])
        is Verdict.PENDING_APPROVAL
    )
    assert aggregate_verdicts([Verdict.ALLOW, Verdict.ALLOW]) is Verdict.ALLOW
    assert aggregate_verdicts([]) is Verdict.DENY


# --------------------------------------------------------------------------
# Approvals
# --------------------------------------------------------------------------


def test_single_valid_approval_allows():
    dec = engine().evaluate(
        request(
            [GateType.HUMAN_APPROVAL],
            approvals=(approval("alice", GateType.HUMAN_APPROVAL),),
        )
    )
    assert dec.allowed
    assert Reason.APPROVAL_SATISFIED in dec.reasons


def test_segregation_of_duties_blocks_self_approval():
    dec = engine().evaluate(
        request(
            [GateType.HUMAN_APPROVAL],
            requester_id="alice",
            approvals=(approval("alice", GateType.HUMAN_APPROVAL),),
        )
    )
    assert not dec.allowed
    assert Reason.SEGREGATION_OF_DUTIES in dec.reasons


def test_anonymous_requester_can_never_satisfy_approval_gate():
    dec = engine().evaluate(
        request(
            [GateType.HUMAN_APPROVAL],
            requester_id="",
            approvals=(approval("alice", GateType.HUMAN_APPROVAL),),
        )
    )
    assert not dec.allowed
    assert Reason.SEGREGATION_OF_DUTIES in dec.reasons


def test_duplicate_approver_counted_once():
    """Treasury needs 2 approvals; the same person twice is still one."""
    dec = engine().evaluate(
        request(
            [GateType.TREASURY],
            approvals=(
                approval("alice", GateType.TREASURY),
                approval("alice", GateType.TREASURY),
            ),
        )
    )
    assert dec.verdict is Verdict.PENDING_APPROVAL
    assert Reason.DUPLICATE_APPROVER in dec.reasons


def test_dual_control_satisfied_by_two_distinct_approvers():
    dec = engine().evaluate(
        request(
            [GateType.TREASURY],
            approvals=(
                approval("alice", GateType.TREASURY),
                approval("bob", GateType.TREASURY),
            ),
        )
    )
    assert dec.allowed


def test_expired_and_revoked_approvals_rejected():
    dec = engine().evaluate(
        request(
            [GateType.HUMAN_APPROVAL],
            approvals=(
                approval(
                    "alice",
                    GateType.HUMAN_APPROVAL,
                    expires_at=NOW - timedelta(minutes=1),
                ),
                approval("bob", GateType.HUMAN_APPROVAL, revoked=True),
            ),
        )
    )
    assert not dec.allowed
    assert Reason.APPROVAL_EXPIRED in dec.reasons
    assert Reason.APPROVAL_REVOKED in dec.reasons


def test_approval_for_another_gate_does_not_count():
    dec = engine().evaluate(
        request([GateType.TRADING], approvals=(approval("alice", GateType.TREASURY),))
    )
    assert not dec.allowed
    assert Reason.APPROVAL_MISSING in dec.reasons


# --------------------------------------------------------------------------
# Modes
# --------------------------------------------------------------------------


def test_closed_mode_denies_even_with_valid_approvals():
    policies = default_policy_set(APPROVERS, OVERRIDERS).with_mode(
        GateType.TRADING, GateMode.CLOSED
    )
    dec = engine(policies).evaluate(
        request([GateType.TRADING], approvals=(approval("alice", GateType.TRADING),))
    )
    assert dec.verdict is Verdict.DENY
    assert Reason.MODE_CLOSED in dec.reasons


def test_open_mode_allows_without_approval():
    policies = default_policy_set(APPROVERS).with_mode(GateType.TRADING, GateMode.OPEN)
    dec = engine(policies).evaluate(request([GateType.TRADING]))
    assert dec.allowed
    assert Reason.MODE_OPEN in dec.reasons


def test_open_mode_cannot_bypass_confirmation_phrase():
    """The non-removable cap survives an operator setting the gate to OPEN."""
    policies = default_policy_set(APPROVERS).with_mode(
        GateType.PRODUCTION, GateMode.OPEN
    )
    dec = engine(policies).evaluate(request([GateType.PRODUCTION]))
    assert dec.verdict is Verdict.DENY
    assert Reason.CONFIRMATION_PHRASE_MISSING in dec.reasons


def test_open_mode_cannot_bypass_risk_ceiling():
    policies = default_policy_set(APPROVERS).with_mode(GateType.RISK, GateMode.OPEN)
    dec = engine(policies).evaluate(request([GateType.RISK], risk_score=0.99))
    assert dec.verdict is Verdict.DENY
    assert Reason.RISK_SCORE_EXCEEDED in dec.reasons


# --------------------------------------------------------------------------
# Emergency override
# --------------------------------------------------------------------------


def _override(principal="root", justification="x" * 60, **kw) -> EmergencyOverride:
    kw.setdefault("issued_at", NOW)
    return EmergencyOverride(principal_id=principal, justification=justification, **kw)


def test_override_accepted_for_authorised_principal():
    policies = default_policy_set(APPROVERS, OVERRIDERS).with_mode(
        GateType.SECURITY, GateMode.EMERGENCY_OVERRIDE
    )
    dec = engine(policies).evaluate(request([GateType.SECURITY], override=_override()))
    assert dec.allowed
    assert Reason.OVERRIDE_ACCEPTED in dec.reasons


def test_compliance_gate_is_never_overridable():
    policies = default_policy_set(APPROVERS, OVERRIDERS).with_mode(
        GateType.COMPLIANCE, GateMode.EMERGENCY_OVERRIDE
    )
    dec = engine(policies).evaluate(
        request([GateType.COMPLIANCE], override=_override())
    )
    assert dec.verdict is Verdict.DENY
    assert Reason.OVERRIDE_FORBIDDEN in dec.reasons


def test_treasury_gate_is_never_overridable():
    policies = default_policy_set(APPROVERS, OVERRIDERS).with_mode(
        GateType.TREASURY, GateMode.EMERGENCY_OVERRIDE
    )
    dec = engine(policies).evaluate(request([GateType.TREASURY], override=_override()))
    assert dec.verdict is Verdict.DENY
    assert Reason.OVERRIDE_FORBIDDEN in dec.reasons


def test_override_rejects_unauthorised_principal_and_short_justification():
    policies = default_policy_set(APPROVERS, OVERRIDERS).with_mode(
        GateType.SECURITY, GateMode.EMERGENCY_OVERRIDE
    )
    eng = engine(policies)
    assert (
        Reason.OVERRIDE_PRINCIPAL_NOT_AUTHORISED
        in eng.evaluate(
            request([GateType.SECURITY], override=_override(principal="mallory"))
        ).reasons
    )
    assert (
        Reason.OVERRIDE_JUSTIFICATION_TOO_SHORT
        in eng.evaluate(
            request([GateType.SECURITY], override=_override(justification="too short"))
        ).reasons
    )


def test_expired_override_rejected():
    policies = default_policy_set(APPROVERS, OVERRIDERS).with_mode(
        GateType.SECURITY, GateMode.EMERGENCY_OVERRIDE
    )
    dec = engine(policies).evaluate(
        request(
            [GateType.SECURITY],
            override=_override(expires_at=NOW - timedelta(seconds=1)),
        )
    )
    assert Reason.OVERRIDE_EXPIRED in dec.reasons


# --------------------------------------------------------------------------
# Production gate: phrase + PNR
# --------------------------------------------------------------------------


def _prod_request(**kw):
    kw.setdefault("runbook_id", "RB-TEST-001")
    kw.setdefault("confirmation_phrase", expected_confirmation_phrase("RB-TEST-001"))
    kw.setdefault(
        "pnr", PnrState(state="Armed", kill_switch_armed=False, observed_at=NOW)
    )
    kw.setdefault(
        "approvals",
        (approval("alice", GateType.PRODUCTION), approval("bob", GateType.PRODUCTION)),
    )
    return request([GateType.PRODUCTION], **kw)


def test_production_gate_happy_path():
    assert engine().evaluate(_prod_request()).allowed


def test_production_gate_rejects_mismatched_phrase():
    dec = engine().evaluate(
        _prod_request(confirmation_phrase="CONFIRM RUNBOOK EXECUTION: RB-OTHER")
    )
    assert dec.verdict is Verdict.DENY
    assert Reason.CONFIRMATION_PHRASE_MISMATCH in dec.reasons


def test_production_gate_denies_when_kill_switch_armed():
    dec = engine().evaluate(
        _prod_request(
            pnr=PnrState(state="Armed", kill_switch_armed=True, observed_at=NOW)
        )
    )
    assert dec.verdict is Verdict.DENY
    assert Reason.PNR_KILL_SWITCH_ARMED in dec.reasons


def test_production_gate_denies_when_pnr_not_armed():
    dec = engine().evaluate(
        _prod_request(
            pnr=PnrState(state="Disarmed", kill_switch_armed=False, observed_at=NOW)
        )
    )
    assert Reason.PNR_NOT_ARMED in dec.reasons


def test_production_gate_denies_when_pnr_unreachable():
    """An unreachable PNR fails closed rather than being skipped."""
    dec = engine().evaluate(
        _prod_request(
            pnr=PnrState(state="Armed", kill_switch_armed=False, reachable=False)
        )
    )
    assert Reason.PNR_UNAVAILABLE in dec.reasons
    assert (
        engine().evaluate(_prod_request(pnr=None)).reasons.count(Reason.PNR_UNAVAILABLE)
        == 1
    )


def test_confirmation_phrase_mismatch_does_not_echo_supplied_value():
    secret = "CONFIRM RUNBOOK EXECUTION: RB-LEAKED-SECRET"
    dec = engine().evaluate(_prod_request(confirmation_phrase=secret))
    assert "RB-LEAKED-SECRET" not in dec.to_json()


# --------------------------------------------------------------------------
# Chaining, serialisation, audit
# --------------------------------------------------------------------------


def test_chain_requires_every_gate_to_pass():
    dec = engine().evaluate(
        request(
            [GateType.HUMAN_APPROVAL, GateType.TRADING],
            approvals=(approval("alice", GateType.HUMAN_APPROVAL),),
        )
    )
    assert not dec.allowed
    assert GateType.TRADING not in dec.denied_gates  # pending, not denied
    assert dec.verdict is Verdict.PENDING_APPROVAL


def test_decision_serialises_and_reports_denied_gates():
    policies = default_policy_set(APPROVERS).with_mode(
        GateType.TRADING, GateMode.CLOSED
    )
    dec = engine(policies).evaluate(request([GateType.TRADING]))
    payload = dec.to_dict()
    assert payload["verdict"] == "deny"
    assert payload["deniedGates"] == ["trading"]
    assert payload["correlationId"] == "corr-1"
    assert dec.to_json()


def test_audit_event_shape_and_severity():
    policies = default_policy_set(APPROVERS).with_mode(
        GateType.TRADING, GateMode.CLOSED
    )
    seen: list[dict] = []
    eng = engine(policies, emit=seen.append)
    eng.evaluate(request([GateType.TRADING]))
    assert len(seen) == 1
    evt = seen[0]
    assert evt["severity"] == "HIGH"
    assert evt["topic"] == "korenet-compliance-errors"
    assert evt["eventType"] == "gate.decision"
    assert evt["correlationId"] == "corr-1"


def test_emit_failure_cannot_silently_permit_an_allow():
    def boom(_evt):
        raise RuntimeError("bus down")

    eng = engine(emit=boom)
    with pytest.raises(RuntimeError):
        eng.evaluate(
            request(
                [GateType.HUMAN_APPROVAL],
                approvals=(approval("alice", GateType.HUMAN_APPROVAL),),
            )
        )


def test_emit_failure_on_deny_is_contained():
    def boom(_evt):
        raise RuntimeError("bus down")

    policies = default_policy_set(APPROVERS).with_mode(
        GateType.TRADING, GateMode.CLOSED
    )
    dec = engine(policies, emit=boom).evaluate(request([GateType.TRADING]))
    assert dec.verdict is Verdict.DENY


# --------------------------------------------------------------------------
# Parsing
# --------------------------------------------------------------------------


def test_request_from_dict_round_trip():
    req = GateRequest.from_dict(
        {
            "action": "settlement.release",
            "requesterId": "svc-1",
            "correlationId": "corr-9",
            "gates": ["treasury", "compliance", "not_a_gate"],
            "approvals": [{"approverId": "alice", "gate": "treasury"}],
            "pnr": {"state": "Armed", "killSwitchArmed": False},
            "riskScore": 0.2,
            "amount": "1500.50",
        }
    )
    assert req.gates == (GateType.TREASURY, GateType.COMPLIANCE)
    assert req.approvals[0].approver_id == "alice"
    assert req.pnr and req.pnr.is_armed()
    assert req.amount == 1500.50


def test_pnr_from_dict_defaults_kill_switch_armed():
    """Absent kill-switch data must be treated as armed, not as safe."""
    assert PnrState.from_dict({"state": "Armed"}).kill_switch_armed is True


def test_policy_from_dict_empty_approvers_fails_closed():
    policies = GatePolicySet.from_dict({"trading": {"mode": "approval_required"}})
    dec = engine(policies).evaluate(
        request([GateType.TRADING], approvals=(approval("alice", GateType.TRADING),))
    )
    assert not dec.allowed
    assert Reason.APPROVER_NOT_AUTHORISED in dec.reasons


def test_unparseable_mode_falls_back_to_approval_required():
    policy = GatePolicy.from_dict(GateType.TRADING, {"mode": "wide_open_please"})
    assert policy.mode is GateMode.APPROVAL_REQUIRED
