"""Arena OMEGAFINAL suite — RBAC, action gating, audit chain, twins, SLA.

Covers: persona entitlement, UNPROVISIONED fail-closed, OBSERVE execution,
GOVERNED propose-never-execute, distinct-approver quorum, self-approval
denial, retry-payment duplicate guard, safe-replay allowlist, hash-chain
integrity, §18 authority-graded display, honest UNAVAILABLE upstreams.
"""

import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from arena import actions as act  # noqa: E402
from arena.audit import AuditTrail  # noqa: E402
from arena.cases import CaseStore  # noqa: E402
from arena.config import ArenaConfig  # noqa: E402
from arena.events import ArenaEvents  # noqa: E402
from arena.rbac import Persona, can_access_workspace, personas_from_claims, workspaces_for  # noqa: E402
from arena.sla import SlaMonitor  # noqa: E402
from arena.security import FleetSecurity  # noqa: E402
from arena.twins import display_state  # noqa: E402
from arena.upstreams import Upstreams  # noqa: E402

CFG = ArenaConfig()
PAYOPS = frozenset({Persona.PAYMENTS_OPERATIONS})
ADMIN = frozenset({Persona.SUPER_ADMIN})
AUDITOR = frozenset({Persona.AUDIT})


# ---------------------------------------------------------------------------
# RBAC
# ---------------------------------------------------------------------------

class TestRbac:
    def test_unprovisioned_when_unverified(self):
        assert personas_from_claims({"verified": False}) == frozenset({Persona.UNPROVISIONED})
        assert personas_from_claims(None) == frozenset({Persona.UNPROVISIONED})

    def test_roles_map_to_personas(self):
        claims = {"verified": True, "roles": ["arena.payments-ops"]}
        assert personas_from_claims(claims) == frozenset({Persona.PAYMENTS_OPERATIONS})

    def test_scp_and_groups_also_map(self):
        claims = {"verified": True, "scp": "arena.audit", "groups": ["arena.risk"]}
        assert personas_from_claims(claims) == frozenset({Persona.AUDIT, Persona.RISK})

    def test_super_admin_sees_all_workspaces(self):
        assert len(workspaces_for(ADMIN)) > 20

    def test_unprovisioned_sees_no_workspaces(self):
        assert workspaces_for(frozenset({Persona.UNPROVISIONED})) == {}

    def test_workspace_entitlement(self):
        assert can_access_workspace(PAYOPS, "payments")
        assert not can_access_workspace(AUDITOR, "liquidity")
        assert can_access_workspace(ADMIN, "liquidity")


# ---------------------------------------------------------------------------
# Audit chain
# ---------------------------------------------------------------------------

class TestAudit:
    def test_chain_links_and_verifies(self):
        a = AuditTrail()
        a.record(actor="op1", action="requery-ledger", target="P1")
        a.record(actor="op2", action="escalate-exception", target="P1")
        v = a.verify_chain()
        assert v["valid"] and v["records"] == 2

    def test_tamper_detected(self):
        a = AuditTrail()
        a.record(actor="op1", action="x")
        rec = a.record(actor="op2", action="y")
        a._records[1]["actor"] = "mallory"
        assert not a.verify_chain()["valid"]

    def test_fail_closed_when_persistence_required(self):
        a = AuditTrail(require_persistence=True)
        with pytest.raises(RuntimeError):
            a.record(actor="op", action="anything")


# ---------------------------------------------------------------------------
# Governed lifecycle
# ---------------------------------------------------------------------------

class TestCases:
    def test_quorum_and_self_approval_denial(self):
        c = CaseStore()
        p = c.propose_governed(action="retry-payment", target="PAY-1",
                               reason="stuck", requested_by="op1",
                               correlation_id="c1", runbook="RB-PAYMENT-RETRY",
                               required_approvals=1)
        with pytest.raises(PermissionError):
            c.approve(p["caseId"], "op1")  # self-approval denied
        c.approve(p["caseId"], "op2")
        assert c.get(p["caseId"])["status"] == "AWAITING_GOVERNED_EXECUTION"
        c.handoff(p["caseId"], "platform", "runbook-exec-123")
        assert c.get(p["caseId"])["status"] == "HANDED_OFF"

    def test_no_handoff_before_quorum(self):
        c = CaseStore()
        p = c.propose_governed(action="x", target="t", reason="r",
                               requested_by="a", correlation_id="c",
                               runbook="RB", required_approvals=1)
        with pytest.raises(ValueError):
            c.handoff(p["caseId"], "platform", "ref")


# ---------------------------------------------------------------------------
# Action layer
# ---------------------------------------------------------------------------

def _emit(name, body, *, idempotency_key, correlation_id):
    return f"mid-{idempotency_key}"


def _registry(upstreams=None, cases=None):
    return act.build_registry(upstreams or Upstreams(CFG, FleetSecurity("arena", "ARENA")),
                              cases or CaseStore(), _emit, 1)


class TestActions:
    def test_observe_executes_with_unconfigured_upstream_honest(self):
        reg = _registry()
        out = act.execute(reg["requery-ledger"], actor="op", personas=PAYOPS,
                          target="PAY-9", reason="checking truth", params={},
                          correlation_id="c1", cases=CaseStore(), governed_approvals=1)
        assert out["executed"]
        res = out["result"]["result"]
        assert res["available"] is False
        assert res["error"]["code"] == "UPSTREAM_NOT_CONFIGURED"

    def test_persona_not_entitled_denied(self):
        reg = _registry()
        with pytest.raises(act.ActionDenied) as e:
            act.execute(reg["escalate-exception"], actor="exec",
                        personas=frozenset({Persona.EXECUTIVE}),
                        target="P1", reason="need eyes", params={},
                        correlation_id="c", cases=CaseStore(), governed_approvals=1)
        assert e.value.code == "PERSONA_NOT_ENTITLED"

    def test_reason_required(self):
        reg = _registry()
        with pytest.raises(act.ActionDenied) as e:
            act.execute(reg["requery-ledger"], actor="op", personas=PAYOPS,
                        target="P1", reason="  ", params={},
                        correlation_id="c", cases=CaseStore(), governed_approvals=1)
        assert e.value.code == "REASON_REQUIRED"

    def test_governed_proposes_never_executes(self):
        cases = CaseStore()
        reg = _registry(cases=cases)
        out = act.execute(reg["trigger-settlement-workflow"], actor="op",
                          personas=PAYOPS, target="SET-1", reason="settlement stuck",
                          params={}, correlation_id="c1", cases=cases,
                          governed_approvals=1)
        assert not out["executed"] and out["governed"]
        proposal = out["proposal"]
        assert proposal["status"] == "PROPOSED"
        assert proposal["detail"]["runbook"] == "RB-SETTLEMENT-WORKFLOW"

    def test_retry_payment_refused_when_progressing(self):
        cases = CaseStore()

        class FakeUp(Upstreams):
            def payment_ledger_truth(self, pid):
                return {"available": True, "data": {"currentState": "SETTLED",
                                                    "authorityLevel": 9}}

        reg = act.build_registry(FakeUp(CFG, FleetSecurity("arena", "ARENA")),
                                 cases, _emit, 1)
        with pytest.raises(act.ActionDenied) as e:
            act.execute(reg["retry-payment"], actor="op", personas=PAYOPS,
                        target="PAY-SETTLED", reason="operator asked", params={},
                        correlation_id="c", cases=cases, governed_approvals=1)
        assert e.value.code == "PAYMENT_ALREADY_PROGRESSING"
        assert cases.list(kind="GOVERNED_PROPOSAL") == []  # no proposal created

    def test_safe_replay_allowlist_enforced(self):
        reg = _registry()
        out = act.execute(reg["replay-safe-event"], actor="op",
                          personas=frozenset({Persona.TECHNICAL_OPERATIONS}),
                          target="LEDGER-1", reason="missed consumer",
                          params={"eventName": "ledger.entry.detected"},
                          correlation_id="c", cases=CaseStore(), governed_approvals=1)
        assert out["result"]["replayed"]

        with pytest.raises(act.ActionDenied) as e:
            act.execute(reg["replay-safe-event"], actor="op",
                        personas=frozenset({Persona.TECHNICAL_OPERATIONS}),
                        target="PAY-1", reason="retry via replay",
                        params={"eventName": "payment.submitted"},
                        correlation_id="c", cases=CaseStore(), governed_approvals=1)
        assert e.value.code == "EVENT_NOT_SAFE_REPLAYABLE"

    def test_case_actions_write_cases(self):
        cases = CaseStore()
        reg = _registry(cases=cases)
        out = act.execute(reg["assign-investigation"], actor="sup",
                          personas=PAYOPS, target="PAY-1",
                          reason="unmatched entry",
                          params={"assignee": "analyst-1"},
                          correlation_id="c", cases=cases, governed_approvals=1)
        case = out["result"]["case"]
        assert case["kind"] == "INVESTIGATION" and case["assignee"] == "analyst-1"


# ---------------------------------------------------------------------------
# §18 display state — no fake finality
# ---------------------------------------------------------------------------

class TestDisplayState:
    def test_no_evidence(self):
        d = display_state(None, CFG)
        assert d["displayState"] == "NO_EVIDENCE"

    def test_low_authority_caps_display(self):
        d = display_state({"currentState": "SETTLED", "authorityLevel": 1}, CFG)
        assert d["displayState"] == "PENDING_EXTERNAL_CONFIRMATION"
        assert d["lastEvidencedState"] == "SETTLED"  # shown, not promoted
        assert d["evidenceGrade"] == "KORENET_SUBMITTED"

    def test_settled_requires_level_7(self):
        d = display_state({"currentState": "SETTLED", "authorityLevel": 6}, CFG)
        assert d["displayState"] == "PENDING_EXTERNAL_CONFIRMATION"
        d = display_state({"currentState": "SETTLED", "authorityLevel": 7}, CFG)
        assert d["displayState"] == "SETTLED"

    def test_final_requires_reconciled_level(self):
        d = display_state({"currentState": "FINAL", "authorityLevel": 8}, CFG)
        assert d["displayState"] == "CREDITED"  # capped below FINAL
        d = display_state({"currentState": "FINAL", "authorityLevel": 9}, CFG)
        assert d["displayState"] == "FINAL"

    def test_internal_states_display_below_thresholds(self):
        d = display_state({"currentState": "ACCEPTED", "authorityLevel": 2}, CFG)
        assert d["displayState"] == "ACCEPTED"  # ACCEPTED isn't in the gated set


# ---------------------------------------------------------------------------
# SLA engine
# ---------------------------------------------------------------------------

class TestSla:
    def test_breach_opens_case_and_emits(self):
        emitted, opened = [], []
        monitor = SlaMonitor(lambda *a, **k: emitted.append(a) or "mid",
                             lambda **k: opened.append(k) or {"caseId": "EXC-1"})
        results = monitor.evaluate_payment(
            payment_id="PAY-OLD",
            started_at="2020-01-01T00:00:00+00:00",
            dimension_states={})  # nothing evidenced
        assert any(r["state"] == "BREACHED" for r in results)
        assert emitted and opened
        assert monitor.breaches()

    def test_met_dimension_not_breached(self):
        monitor = SlaMonitor(lambda *a, **k: "mid", lambda **k: {"caseId": "x"})
        results = monitor.evaluate_payment(
            payment_id="PAY-OK",
            started_at="2020-01-01T00:00:00+00:00",
            dimension_states={"confirmation": "PROVEN", "posting": "PROVEN",
                              "settlement": "SETTLED", "reconciliation": "PROVEN"})
        assert all(r["state"] == "MET" for r in results)


# ---------------------------------------------------------------------------
# Events + upstreams honesty
# ---------------------------------------------------------------------------

class TestHonesty:
    def test_events_fail_closed_without_transport(self, monkeypatch):
        monkeypatch.delenv("SERVICE_BUS_FQDN", raising=False)
        monkeypatch.delenv("SERVICE_BUS_CONNECTION_STRING", raising=False)
        ev = ArenaEvents()
        assert ev.transport == "DISABLED_FAIL_CLOSED"
        assert ev.emit("arena.action.executed", {"x": 1},
                       idempotency_key="k1", correlation_id="c") is None

    def test_upstream_unconfigured_is_unavailable(self):
        up = Upstreams(ArenaConfig(), FleetSecurity("arena", "ARENA"))
        for name in ("pcf_health", "bridge_map", "ledger_sources"):
            res = getattr(up, name)()
            assert res["available"] is False
            assert res["error"]["code"] == "UPSTREAM_NOT_CONFIGURED"


# ---------------------------------------------------------------------------
# HTTP surface (dependency-overridden identity, like PCF tests)
# ---------------------------------------------------------------------------

@pytest.fixture
def http_client():
    from fastapi.testclient import TestClient
    from arena import app as app_mod

    class _C:
        claims = {"verified": True, "sub": "tester",
                  "roles": ["arena.super-admin"], "auth_method": "test"}
        actor = "tester"
        personas = frozenset({Persona.SUPER_ADMIN})

    app_mod.app.dependency_overrides[app_mod._ctx] = lambda: _C()
    yield TestClient(app_mod.app), app_mod
    app_mod.app.dependency_overrides.clear()


def test_health_and_readyz(http_client):
    c, _ = http_client
    assert c.get("/health").json()["service"] == "arena"
    # readyz honestly reports missing upstreams/keys — 503 in test env
    assert c.get("/readyz").status_code in (200, 503)


def test_me_and_workspaces(http_client):
    c, _ = http_client
    assert c.get("/api/v1/arena/me").json()["actor"] == "tester"
    assert len(c.get("/api/v1/arena/workspaces").json()["workspaces"]) > 20


def test_action_http_governed_flow(http_client):
    c, app_mod = http_client
    r = c.post("/api/v1/arena/actions/trigger-settlement-workflow",
               json={"target": "SET-1", "reason": "operator request", "correlationId": "arena-governed-test"})
    body = r.json()
    assert r.status_code == 200 and body["governed"]
    assert body["correlationId"] == "arena-governed-test"
    case_id = body["proposal"]["caseId"]

    # self-approval denied (same actor)
    r2 = c.post(f"/api/v1/arena/proposals/{case_id}/approve")
    assert r2.status_code == 403

    # distinct approver via a second principal
    class _C2:
        claims = {"verified": True, "sub": "approver", "auth_method": "test"}
        actor = "approver"
        personas = frozenset({Persona.SUPER_ADMIN})
    app_mod.app.dependency_overrides[app_mod._ctx] = lambda: _C2()
    r3 = c.post(f"/api/v1/arena/proposals/{case_id}/approve")
    assert r3.json()["status"] == "AWAITING_GOVERNED_EXECUTION"
    r4 = c.post(f"/api/v1/arena/proposals/{case_id}/handoff",
                json={"handoffRef": "runbook-exec-99"})
    assert r4.json()["status"] == "HANDED_OFF"


def test_audit_records_action(http_client):
    c, app_mod = http_client
    before = len(app_mod.AUDIT.list())
    c.post("/api/v1/arena/actions/requery-ledger",
            json={"target": "P1", "reason": "check status", "correlationId": "arena-audit-test"})
    records = app_mod.AUDIT.list()
    assert len(records) > before
    assert records[0]["action"] == "requery-ledger"
    assert app_mod.AUDIT.verify_chain()["valid"]


def test_unknown_persona_gets_403_on_workspace(http_client):
    c, app_mod = http_client

    class _NoRole:
        claims = {"verified": True, "sub": "outsider", "auth_method": "test"}
        actor = "outsider"
        personas = frozenset({Persona.UNPROVISIONED})
    app_mod.app.dependency_overrides[app_mod._ctx] = lambda: _NoRole()
    assert c.get("/api/v1/arena/workspaces/payments").status_code == 403
    r = c.post("/api/v1/arena/actions/requery-ledger",
               json={"target": "P1", "reason": "try", "correlationId": "arena-rbac-test"})
    assert r.status_code == 403


def test_action_requires_caller_correlation_before_side_effects(http_client):
    client, app_mod = http_client
    before = len(app_mod.AUDIT.list())
    response = client.post("/api/v1/arena/actions/requery-ledger",
                           json={"target": "P1", "reason": "check status"})
    assert response.status_code == 422
    assert response.json()["detail"]["error"] == "CORRELATION_ID_REQUIRED"
    assert len(app_mod.AUDIT.list()) == before
