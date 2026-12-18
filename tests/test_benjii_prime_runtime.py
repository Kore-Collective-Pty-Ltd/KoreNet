"""Tests for the Benjii Prime runtime end-state (loop, policy, approvals,
break-glass, simulation, agents, event bus, release planning).

Pure offline: uses the in-memory event bus, no Azure credentials, no production
config. Validates the acceptance criteria in the Benjii Prime final end state.
"""

from __future__ import annotations

import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "services", "shared"))

from benjii_approvals import ApprovalError, ApprovalManager  # noqa: E402
from benjii_agents import NotificationAgent  # noqa: E402
from benjii_audit import AuditTrail  # noqa: E402
from benjii_breakglass import BreakGlassError, BreakGlassManager  # noqa: E402
from benjii_eventbus import TOPICS, InMemoryEventBus  # noqa: E402
from benjii_policy import PolicyEngine  # noqa: E402
from benjii_prime_runtime import build_runtime  # noqa: E402
from benjii_runtime_domain import (  # noqa: E402
    ApprovalDecision,
    Environment,
    ExecutionStatus,
    RiskLevel,
    SimulationPhase,
    SuiteOutcome,
)
from benjii_simulation import SimulationRunner  # noqa: E402


# ------------------------------------------------------------------- fixtures
@pytest.mark.parametrize("sender", [None, object()])
@pytest.mark.parametrize("level", ["INFO", "WARNING", "CRITICAL"])
def test_notification_missing_sender_routes_failure_with_correlation(sender, level):
    errors = []
    agent = NotificationAgent(sender, error_router=lambda *args: errors.append(args))
    result = agent.send(
        level=level, category="payment", title="Offline test", message="Test only",
        correlation_id="notification-missing-sender",
    )
    assert result.status == ExecutionStatus.FAILED
    assert result.correlation_id == "notification-missing-sender"
    assert "sender is not configured" in result.detail
    assert result.output.get("delivered") is not True
    assert result.output["errorTopic"] == TOPICS["infrastructure_errors"]
    assert len(errors) == 1
    category, message, detail, correlation_id = errors[0]
    assert category == "infrastructure"
    assert "sender is not configured" in message
    assert detail == {
        "level": level, "category": "payment", "title": "Offline test",
        "message": "Test only",
    }
    assert correlation_id == result.correlation_id


@pytest.mark.parametrize("outcome", [True, False, RuntimeError("offline sender failure")])
def test_notification_sender_contract_and_error_routing(outcome):
    calls = []
    errors = []

    def sender(*args):
        calls.append(args)
        if isinstance(outcome, Exception):
            raise outcome
        return outcome

    agent = NotificationAgent(sender, error_router=lambda *args: errors.append(args))
    result = agent.send(
        level="warning", category="release", title="Offline test", message="Test only",
        correlation_id="notification-sender-contract",
    )
    assert calls == [(
        "WARNING", "release", "korenet-ops-release", "Offline test", "Test only",
        "notification-sender-contract",
    )]
    assert result.correlation_id == "notification-sender-contract"
    if outcome is True:
        assert result.status == ExecutionStatus.SUCCESS
        assert result.output == {
            "level": "WARNING", "category": "release", "channel": "korenet-ops-release",
            "delivered": True,
        }
        assert errors == []
    else:
        assert result.status == ExecutionStatus.FAILED
        assert result.output.get("delivered") is not True
        assert len(errors) == 1
        assert errors[0][0] == "infrastructure"
        assert errors[0][3] == result.correlation_id
        assert result.output["errorTopic"] == TOPICS["infrastructure_errors"]


@pytest.fixture
def runtime(monkeypatch):
    monkeypatch.setenv("RUNTIME_ENV", "staging")
    monkeypatch.setenv("SAFE_MODE", "false")
    monkeypatch.delenv("TEAMS_WEBHOOK_URL", raising=False)
    return build_runtime(force_in_memory=True)


def test_offline_production_readiness_requires_explicit_inmemory_opt_in(
    monkeypatch,
):
    monkeypatch.setenv("RUNTIME_ENV", "production")
    monkeypatch.setenv("BENJII_ALLOW_INMEMORY", "true")
    monkeypatch.setenv("SQGA_ENFORCE", "false")
    monkeypatch.delenv("SERVICE_BUS_NAMESPACE_FQDN", raising=False)
    monkeypatch.delenv("KORENET_LICK_HMAC_KEY", raising=False)

    runtime = build_runtime(force_in_memory=True)

    readiness = runtime.handle_command(
        {
            "command": "VALIDATE_DEPLOYMENT_READINESS",
            "correlationId": "test-offline-production-readiness",
            "params": {},
        }
    )
    assert readiness["status"] == "SUCCESS"


# ------------------------------------------------------------------- policy
def test_unknown_action_is_denied_default_deny():
    eng = PolicyEngine(environment=Environment.STAGING, safe_mode=False)
    d = eng.evaluate("delete_the_universe")
    assert d.allowed is False
    assert d.hard_stop is True
    assert "unknown action" in d.reason


def test_unknown_action_denied_even_under_break_glass():
    eng = PolicyEngine(environment=Environment.PRODUCTION, safe_mode=False)
    d = eng.evaluate("totally_unknown", break_glass_active=True)
    assert d.allowed is False


def test_critical_prod_action_requires_exec_and_security():
    eng = PolicyEngine(environment=Environment.PRODUCTION, safe_mode=False)
    d = eng.evaluate("release_payment")
    assert d.requires_approval is True
    assert set(d.required_approvals) == {"executive", "security"}
    assert d.risk == RiskLevel.CRITICAL


def test_safe_mode_hard_stops_high_risk():
    eng = PolicyEngine(environment=Environment.STAGING, safe_mode=True)
    d = eng.evaluate("lock_vault")
    assert d.allowed is False
    assert d.hard_stop is True


def test_low_risk_action_allowed_without_approval():
    eng = PolicyEngine(environment=Environment.STAGING, safe_mode=False)
    d = eng.evaluate("run_extreme_simulation")
    assert d.allowed is True
    assert d.requires_approval is False


# ------------------------------------------------------------------- approvals
def test_approval_flow_dedup_and_completion():
    mgr = ApprovalManager(default_ttl_seconds=60)
    req = mgr.create_request(
        action_name="release_payment",
        source_event_id="e1",
        correlation_id="c1",
        required_approvals=["executive", "security"],
    )
    # duplicate executive grant dedups
    mgr.record_decision(
        ApprovalDecision(req.action_id, "c1", "alice", "executive", True)
    )
    mgr.record_decision(
        ApprovalDecision(req.action_id, "c1", "alice2", "executive", True)
    )
    assert not mgr.is_fully_approved(req.action_id)
    mgr.record_decision(ApprovalDecision(req.action_id, "c1", "bob", "security", True))
    assert mgr.is_fully_approved(req.action_id)


def test_approval_wrong_role_rejected():
    mgr = ApprovalManager(default_ttl_seconds=60)
    req = mgr.create_request(
        action_name="lock_vault",
        source_event_id="e1",
        correlation_id="c1",
        required_approvals=["security"],
    )
    with pytest.raises(ApprovalError):
        mgr.record_decision(
            ApprovalDecision(req.action_id, "c1", "x", "operations", True)
        )


def test_approval_expiry():
    mgr = ApprovalManager(default_ttl_seconds=-1)
    req = mgr.create_request(
        action_name="lock_vault",
        source_event_id="e1",
        correlation_id="c1",
        required_approvals=["security"],
    )
    expired = mgr.expire_stale()
    assert any(s.action_id == req.action_id for s in expired)


# ------------------------------------------------------------------- break-glass
def test_break_glass_ttl_enforced():
    bg = BreakGlassManager(default_ttl_seconds=1, max_ttl_seconds=10)
    with pytest.raises(BreakGlassError):
        bg.activate(
            activated_by="op", reason="incident", correlation_id="c", ttl_seconds=99
        )


def test_break_glass_activation_and_state():
    bg = BreakGlassManager(default_ttl_seconds=60, max_ttl_seconds=3600)
    st = bg.activate(activated_by="op", reason="incident", correlation_id="c")
    assert st.active and bg.is_active()
    bg.deactivate(deactivated_by="op")
    assert not bg.is_active()


# ------------------------------------------------------------------- simulation
def test_simulation_phases_independent():
    runner = SimulationRunner(live_connectors_enabled=False, seed=7)
    for phase in SimulationPhase:
        res = runner.run_phase(phase)
        assert res.phase == phase
        assert res.metrics["liveConnectors"] is False


def test_simulation_suite_aggregates():
    runner = SimulationRunner(seed=1)
    suite = runner.run_suite()
    assert suite.outcome in (
        SuiteOutcome.PASS,
        SuiteOutcome.CONDITIONAL_PASS,
        SuiteOutcome.FAIL,
    )
    assert len(suite.phases) == 3


# ------------------------------------------------------------------- audit
def test_audit_chain_tamper_detection():
    trail = AuditTrail()
    trail.append("test", "a", {"x": 1}, correlation_id="c")
    trail.append("test", "b", {"y": 2}, correlation_id="c")
    assert trail.validate() is True
    # tamper
    trail._records[0].detail["x"] = 999  # type: ignore[attr-defined]
    assert trail.validate() is False


# ------------------------------------------------------------------- loop e2e
def test_loop_runs_simulation_command(runtime):
    result = runtime.handle_command(
        {"command": "RUN_FULL_SIMULATION_SUITE", "correlationId": "c1", "params": {}}
    )
    assert result["status"] == "SUCCESS"
    assert runtime.metrics.simulation_runs >= 1


def test_loop_blocks_unknown_command_malformed(runtime):
    result = runtime.handle_command({"command": "NOT_A_COMMAND"})
    assert result["status"] == "REJECTED"


def test_loop_missing_approval_creates_request_and_no_execution(runtime):
    # release_payment in staging needs 'operations' approval -> pending
    result = runtime.handle_command(
        {
            "command": "RELEASE_PAYMENT",
            "correlationId": "c2",
            "params": {"paymentId": "P1"},
        }
    )
    assert result["status"] == "PENDING_APPROVAL"
    assert "actionId" in result
    # nothing executed
    assert runtime.metrics.executions_success == 0


def test_loop_approval_then_execution(runtime):
    result = runtime.handle_command(
        {
            "command": "RELEASE_PAYMENT",
            "correlationId": "c3",
            "params": {"paymentId": "P2"},
        }
    )
    action_id = result["actionId"]
    granted = runtime.handle_command(
        {
            "command": "APPROVAL_GRANTED",
            "correlationId": "c3",
            "params": {
                "actionId": action_id,
                "approver": "op",
                "approverRole": "operations",
            },
        }
    )
    assert granted["status"] == "APPROVED_AND_EXECUTED"
    assert granted["execution"]["status"] == "SUCCESS"


def test_break_glass_allows_known_action_but_flags_and_audits(runtime):
    runtime.handle_command(
        {
            "command": "ACTIVATE_BREAK_GLASS",
            "correlationId": "bg",
            "params": {"reason": "sev1", "ttlSeconds": 120},
        }
    )
    assert runtime.break_glass.is_active()
    # reroute_traffic normally needs approval in prod but staging is direct;
    # under break-glass a known eligible action executes flagged BREAK_GLASS.
    result = runtime.handle_command(
        {
            "command": "REROUTE_TRAFFIC",
            "correlationId": "bg",
            "params": {"target": "dr"},
        }
    )
    assert result["status"] == "SUCCESS"
    assert result["breakGlass"] is True


def test_break_glass_still_blocks_unknown(runtime):
    runtime.handle_command(
        {
            "command": "ACTIVATE_BREAK_GLASS",
            "correlationId": "bg2",
            "params": {"reason": "sev1"},
        }
    )
    # Malformed/unknown command still rejected by the brain.
    result = runtime.handle_command({"command": "UNKNOWN_XYZ"})
    assert result["status"] == "REJECTED"


def test_agent_error_routes_to_error_topic(runtime):
    # hold_payment without paymentId -> agent failure -> payment error topic
    runtime.handle_command(
        {"command": "HOLD_PAYMENT", "correlationId": "err", "params": {}}
    )
    payment_errors = runtime.event_bus.peek(TOPICS["payment_errors"])
    assert any(e.event_type == "error" for e in payment_errors)


def test_readiness_report_generated(runtime):
    result = runtime.handle_command(
        {
            "command": "VALIDATE_DEPLOYMENT_READINESS",
            "correlationId": "rdy",
            "params": {},
        }
    )
    assert result["status"] == "SUCCESS"
    assert result["execution"]["output"]["ready"] is True


def test_prepare_prod_release_produces_plans(runtime):
    result = runtime.handle_command(
        {
            "command": "PREPARE_PROD_RELEASE",
            "correlationId": "rel",
            "params": {"imageTag": "20260705-v1"},
        }
    )
    assert result["status"] == "SUCCESS"
    out = result["execution"]["output"]
    assert "releasePlan" in out and "rollbackPlan" in out
    assert out["releasePlan"]["strategy"] == "manual-approval-canary"


def test_canary_validation(runtime):
    result = runtime.handle_command(
        {
            "command": "VALIDATE_CANARY",
            "correlationId": "can",
            "params": {"releaseId": "rel-1", "metrics": {"errorRatePct": 0.1}},
        }
    )
    assert result["status"] == "SUCCESS"
    assert result["execution"]["output"]["healthy"] is True


def test_metrics_snapshot_shape(runtime):
    runtime.handle_command(
        {"command": "RUN_EXTREME_SIMULATION", "correlationId": "m", "params": {}}
    )
    snap = runtime.loop.metrics_snapshot()
    assert "benjii_commands_total" in snap
    assert snap["benjii_simulation_runs_total"] >= 1


def test_status_events_emitted(runtime):
    runtime.handle_command(
        {"command": "RUN_EXTREME_SIMULATION", "correlationId": "s", "params": {}}
    )
    intake = runtime.event_bus.peek(TOPICS["command_intake"])
    status = runtime.event_bus.peek(TOPICS["infrastructure_status"])
    assert intake and status


def test_audit_integrity_after_run(runtime):
    runtime.handle_command(
        {"command": "RUN_EXTREME_SIMULATION", "correlationId": "ai", "params": {}}
    )
    assert runtime.audit.validate() is True
    assert len(runtime.audit) > 0


# ---------------------------------------------------------------- SQGA (real)
def test_sqga_signs_and_anchors(monkeypatch):
    monkeypatch.setenv("RUNTIME_ENV", "production")
    monkeypatch.setenv("SAFE_MODE", "false")
    monkeypatch.setenv("BENJII_ALLOW_INMEMORY", "true")
    monkeypatch.setenv("KORENET_LICK_HMAC_KEY", "unit-lick-key-0123456789abcdef")
    monkeypatch.delenv("TEAMS_WEBHOOK_URL", raising=False)
    rt = build_runtime(force_in_memory=True)
    rt.handle_command(
        {"command": "RUN_EXTREME_SIMULATION", "correlationId": "sqga", "params": {}}
    )
    s = rt.audit.sqga_status()
    assert s["enabled"] is True and s["enforced"] is True
    assert s["signedRecords"] > 0
    assert s["lickVerified"] is True
    assert s["chainValid"] is True
    assert rt.audit.validate() is True


def test_sqga_fail_closed_without_key(monkeypatch):
    monkeypatch.setenv("RUNTIME_ENV", "production")
    monkeypatch.setenv("BENJII_ALLOW_INMEMORY", "true")
    monkeypatch.delenv("KORENET_LICK_HMAC_KEY", raising=False)
    monkeypatch.delenv("LICK_KEY_BENJII_PRIME", raising=False)
    with pytest.raises(Exception):
        build_runtime(force_in_memory=True)


def test_eventbus_fail_closed_in_production(monkeypatch):
    from benjii_eventbus import EventBusError, build_event_bus

    monkeypatch.setenv("RUNTIME_ENV", "production")
    monkeypatch.delenv("SERVICE_BUS_NAMESPACE_FQDN", raising=False)
    monkeypatch.delenv("BENJII_ALLOW_INMEMORY", raising=False)
    with pytest.raises(EventBusError):
        build_event_bus()


def test_compliance_requires_valid_koreid():
    from benjii_agents import ComplianceAgent
    from benjii_runtime_domain import ExecutionStatus

    agent = ComplianceAgent(require_provider=False)
    res = agent.execute(
        "compliance_validate", {"subject": "not-a-koreid"}, correlation_id="c"
    )
    assert res.status == ExecutionStatus.FAILED  # invalid KoreID rejected


def test_compliance_fail_closed_in_production_without_provider():
    import koreid
    from benjii_agents import ComplianceAgent
    from benjii_runtime_domain import ExecutionStatus

    kid = koreid.mint("CUST", "BENJII", {"n": "1"})
    agent = ComplianceAgent(require_provider=True)
    res = agent.execute(
        "compliance_validate",
        {"subject": "acme", "subjectKoreId": kid},
        correlation_id="c",
    )
    assert res.status == ExecutionStatus.FAILED  # no provider + enforced -> fail-closed


def test_compliance_provider_clears():
    import koreid
    from benjii_agents import ComplianceAgent
    from benjii_runtime_domain import ExecutionStatus

    kid = koreid.mint("CUST", "BENJII", {"n": "2"})
    provider = lambda subject, params: {
        "sanctions": "CLEAR",
        "aml": "CLEAR",
        "kyc": "VERIFIED",
    }
    agent = ComplianceAgent(provider, require_provider=True)
    res = agent.execute(
        "compliance_validate",
        {"subject": "acme", "subjectKoreId": kid},
        correlation_id="c",
    )
    assert res.status == ExecutionStatus.SUCCESS
    assert res.output["checks"]["sanctions"] == "CLEAR"
