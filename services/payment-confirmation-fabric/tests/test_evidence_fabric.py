"""Bank Evidence & Ops Fabric tests — addendum §62 acceptance cases."""

import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from pcf import opsmessaging, supervisor, twin as twin_mod  # noqa: E402
from pcf.evidence_access import (  # noqa: E402
    AccessRequestRegister,
    BankEvidenceAccessProfile,
    CapabilityStatus,
    EvidenceAccessRegistry,
)
from pcf.flightrecorder import FlightRecorder  # noqa: E402
from pcf.gateway import (  # noqa: E402
    BankEvidenceGateway,
    EvidencePrecedencePolicy,
    EvidenceResponseEnvelope,
    EvidenceVault,
    completeness_vector,
    data_quality_findings,
    detect_conflict,
    resolve_missing,
)

PAY = {"kore_id": "K-1", "uetr": "4e16f4e5-dd90-59e3-a990-a5fee01f07ba",
       "correlation_id": "corr-1"}


def _registry(caps=None):
    prof = BankEvidenceAccessProfile(
        bank="TESTBANK", authentication_method="SFTP_KEY",
        credential_reference="KSSCP_FEED_TESTBANK_SFTP_*",
        capabilities=dict(caps or {}),
    )
    return EvidenceAccessRegistry([prof], "hash", "1.0")


def _gateway(caps=None, vault=None):
    return BankEvidenceGateway(_registry(caps), vault=vault or EvidenceVault())


# ------------------------------------------- §4/§5 capability classification

def test_capability_classification_honest():
    reg = _registry({"GL_ENTRY": CapabilityStatus.AVAILABLE_CREDENTIAL_MISSING})
    p = reg.profile("TESTBANK")
    assert p.capability("GL_ENTRY") == "AVAILABLE_CREDENTIAL_MISSING"
    assert not p.access_ready("GL_ENTRY")
    assert p.capability("NOSTRO") == "UNKNOWN"  # undeclared ≠ available


def test_access_request_lifecycle():
    reg = AccessRequestRegister()
    r = reg.require("FNB", "GL_ENTRY")
    assert r.state == "REQUEST_PREPARED"
    assert r.transition("BANK_NOTIFIED", actor="ops")
    assert r.transition("BANK_ACKNOWLEDGED", actor="bank")
    assert r.transition("SECURITY_REVIEW", actor="bank")
    assert r.transition("APPROVED", actor="bank")
    assert r.transition("CREDENTIAL_SCOPE_PROVISIONED", actor="bank")
    assert r.transition("CONFIGURED", actor="ops")
    assert r.transition("VALIDATED", actor="ops")
    assert r.transition("ACTIVE", actor="ops")
    assert r.state == "ACTIVE"


def test_declined_access_is_terminal_no_bypass():
    reg = AccessRequestRegister()
    r = reg.require("FNB", "GL_ENTRY")
    r.transition("BANK_NOTIFIED", actor="ops")
    r.transition("BANK_ACKNOWLEDGED", actor="bank")
    r.transition("SECURITY_REVIEW", actor="bank")
    r.transition("DECLINED", actor="bank")
    assert r.state == "DECLINED"
    # no path back — §12 no automatic bypass
    assert not r.transition("CONFIGURED", actor="ops")


def test_access_request_dedupes():
    reg = AccessRequestRegister()
    a = reg.require("FNB", "GL_ENTRY")
    b = reg.require("FNB", "GL_ENTRY")
    assert a.request_id == b.request_id


# ---------------------------------------------------------- gateway dispatch

def test_missing_permission_opens_access_request_not_retry():
    gw = _gateway({"GL_ENTRY": CapabilityStatus.AVAILABLE_SCOPE_MISSING})
    r = gw.request("GET_GL_ENTRY", bank="TESTBANK", payment=PAY)
    assert r.outcome == "ACCESS_REQUIRED"
    assert r.alert == "KRPT.BEV.ACCESS_REQUIRED"
    assert gw.access_requests.all()  # workflow opened
    # §45 — second call does not spam new requests
    gw.request("GET_GL_ENTRY", bank="TESTBANK", payment=PAY)
    assert len(gw.access_requests.all()) == 1


def test_unsupported_capability_never_fabricates():
    gw = _gateway({"HOLDS": CapabilityStatus.NOT_SUPPORTED})
    r = gw.request("GET_HOLD_STATUS", bank="TESTBANK", payment=PAY)
    assert r.outcome == "CAPABILITY_NOT_AVAILABLE"


def test_authorised_adapter_returns_evidence():
    gw = _gateway({"GL_ENTRY": CapabilityStatus.AVAILABLE_AUTHORISED})
    gw.register_adapter(
        "GET_GL_ENTRY",
        lambda env, pay: EvidenceResponseEnvelope(
            evidence_request_id=env.evidence_request_id, bank=env.bank,
            evidence_type="GL_ENTRY", status="OK", classification="AUTHORITATIVE",
            observed_at="2026-10-02T10:00:08Z", effective_at="2026-10-02T10:00:08Z",
            retrieved_at=datetime.now(timezone.utc).isoformat(),
            source_system="bank-gl", bank_reference="GL-9921",
            evidence_reference="stmt/e1", raw_evidence_hash=None,
            trace_id=env.trace_id, payload={"posting": "GL-9921"},
        ),
    )
    r = gw.request("GET_GL_ENTRY", bank="TESTBANK", payment=PAY)
    assert r.outcome == "EVIDENCE_RECEIVED"
    assert r.response.classification == "AUTHORITATIVE"
    # §37 — evidence preserved in vault, hash-anchored
    assert gw.vault.records() and r.vault_record["stored"]


def test_request_envelope_carries_identity():
    gw = _gateway({})
    r = gw.request("GET_PAYMENT_STATUS", bank="TESTBANK", payment=PAY)
    e = r.request
    assert e.kore_id == "K-1" and e.uetr == PAY["uetr"]
    assert e.correlation_id == "corr-1" and e.trace_id
    assert e.authorisation_context == "EVIDENCE_READ_IDENTITY"  # §7 separation


def test_adapter_failure_trips_circuit_breaker():
    gw = _gateway({"GL_ENTRY": CapabilityStatus.AVAILABLE_AUTHORISED})
    def boom(env, pay):
        raise RuntimeError("bank api down")
    gw.register_adapter("GET_GL_ENTRY", boom)
    for _ in range(3):
        gw.request("GET_GL_ENTRY", bank="TESTBANK", payment=PAY)
    r = gw.request("GET_GL_ENTRY", bank="TESTBANK", payment=PAY)
    assert r.outcome == "CIRCUIT_OPEN"


# ------------------------------------------------------------------- vault

def test_vault_tamper_evident_and_masks_account_numbers():
    v = EvidenceVault()
    resp = EvidenceResponseEnvelope(
        evidence_request_id="ERQ-1", bank="B", evidence_type="GL_ENTRY",
        status="OK", classification="AUTHORITATIVE", observed_at=None,
        effective_at=None, retrieved_at=datetime.now(timezone.utc).isoformat(),
        source_system="gl", bank_reference="r1", evidence_reference="e1",
        raw_evidence_hash=None, trace_id="t1",
        payload={"account": "10277185279", "amount": "1000"},
    )
    v.store(resp, resp.payload)
    rec = v.records()[0]
    assert "***" in rec["payload"]["account"]  # §91 field-level masking
    assert v.verify() is True
    v._records[0]["payload"]["amount"] = "9999"
    assert v.verify() is False


def test_stale_evidence_flagged_not_deleted():
    gw = _gateway({"AVAILABLE_BALANCE": CapabilityStatus.AVAILABLE_AUTHORISED})
    gw.register_adapter(
        "GET_AVAILABLE_BALANCE",
        lambda env, pay: EvidenceResponseEnvelope(
            evidence_request_id=env.evidence_request_id, bank=env.bank,
            evidence_type="AVAILABLE_BALANCE", status="OK",
            classification="DIRECT_OBSERVATION", observed_at=None,
            effective_at=None,
            retrieved_at=(datetime.now(timezone.utc) - timedelta(hours=2)).isoformat(),
            source_system="ais", bank_reference=None, evidence_reference=None,
            raw_evidence_hash=None, trace_id=env.trace_id,
            payload={}, freshness_window_seconds=900,
        ),
    )
    r = gw.request("GET_AVAILABLE_BALANCE", bank="TESTBANK", payment=PAY)
    assert r.alert == "EVIDENCE_STALE"
    assert r.response.is_stale()


# ------------------------------------------------- resolver/conflict/quality

def test_missing_evidence_resolver_maps_legs():
    plan = resolve_missing({"bankGlPosted": "UNOBSERVED", "visible": "PROVEN"})
    assert plan == [{"leg": "bankGlPosted", "state": "UNOBSERVED",
                     "verb": "GET_GL_ENTRY"},
                    {"leg": "bankGlPosted", "state": "UNOBSERVED",
                     "verb": "GET_GL_POSTING_STATUS"}]


def test_evidence_conflict_detected():
    conflict = detect_conflict([
        {"fact": "gl_posted", "value": "POSTED", "source": "bank_ops",
         "classification": "BANK_REPORTED"},
        {"fact": "gl_posted", "value": "NOT_FOUND", "source": "bank_gl",
         "classification": "AUTHORITATIVE"},
    ])
    assert conflict and conflict["type"] == "EVIDENCE_CONFLICT"
    assert detect_conflict([
        {"fact": "x", "value": "1", "source": "a"},
        {"fact": "x", "value": "1", "source": "b"},
    ]) is None


def test_completeness_vector_per_domain():
    v = completeness_vector(
        {"settlementFinal": "PROVEN", "bankGlPosted": "PROVEN",
         "customerLedgerPosted": "UNOBSERVED", "visible": "PROVEN",
         "available": "UNOBSERVED", "spendable": "UNOBSERVED"},
        hold_evidence=True,
    )
    assert v["settlementEvidence"] == "COMPLETE"
    assert v["customerLedgerEvidence"] == "MISSING"
    assert v["holdEvidence"] == "COMPLETE"


def test_data_quality_flags_bad_evidence():
    findings = data_quality_findings(
        {"statement_entries": [
            {"id": 1, "account_servicer_reference": "R1"},
            {"id": 2, "account_servicer_reference": "R1"},  # dup
        ]},
        uetr="not-a-uuid",
    )
    kinds = {f["defect"] for f in findings}
    assert "MALFORMED_UETR" in kinds
    assert "DUPLICATE_STATEMENT_REFERENCE" in kinds


def test_precedence_policy_per_bank():
    pol = EvidencePrecedencePolicy({"FNB": {"bankGlPosted": ["bank_gl_api", "statement"]}})
    picked = pol.select("FNB", "bankGlPosted", [
        {"source": "statement", "classification": "DIRECT_OBSERVATION"},
        {"source": "bank_gl_api", "classification": "AUTHORITATIVE"},
    ])
    assert picked["source"] == "bank_gl_api"


# ------------------------------------------------------------- ops messaging

def test_ops_case_dedup_and_reported_resolved_not_closed():
    gw = opsmessaging.BankOperationsMessagingGateway()
    m1, c1 = gw.send("GL_POSTING_EXCEPTION", bank="FNB",
                     problem_key="PAY-1:gl", payload={}, payment=PAY)
    m2, c2 = gw.send("GL_POSTING_EXCEPTION", bank="FNB",
                     problem_key="PAY-1:gl", payload={}, payment=PAY)
    assert c1.case_id == c2.case_id  # §31 dedupe
    state = gw.receive_reply(c1.case_id, "RESOLVED")
    assert state == "BANK_REPORTED_RESOLVED_PENDING_VERIFICATION"  # §52
    gw.verify_case_closure(c1.case_id, verified=True, actor="assurance")
    assert gw.case(c1.case_id).state == "VERIFIED_CLOSED"


def test_ops_routing_per_problem_ownership():
    assert opsmessaging.route_for_problem("GL_POSTING_EXCEPTION") == "PAYMENTS_OPERATIONS"
    assert opsmessaging.route_for_problem("NOSTRO_BREAK") == "TREASURY_OPERATIONS"
    assert opsmessaging.route_for_problem("ACCESS_REQUEST") == "TECHNOLOGY_OPERATIONS"
    assert opsmessaging.route_for_problem("HOLD_QUERY") == "RISK"
    assert opsmessaging.route_for_problem("INCIDENT") == "MANAGEMENT"
    # §30 — no financial instruction verbs in the vocabulary
    assert "SUBMIT_PAYMENT" not in opsmessaging.MESSAGE_TYPES
    assert "EXECUTE" not in opsmessaging.MESSAGE_TYPES


def test_ops_message_never_creates_payment():
    """§55 — the ops vocabulary contains no instruction surface at all."""
    gw = opsmessaging.BankOperationsMessagingGateway()
    for mt in ("EVIDENCE_REQUEST", "STATUS_REQUEST", "HOLD_QUERY", "RESOLUTION"):
        msg, _ = gw.send(mt, bank="FNB", problem_key=f"p:{mt}",
                         payload={}, payment=PAY)
        assert msg.message_type == mt  # observational only


# ---------------------------------------------------------------- twin/replay

def test_twin_projects_next_expected_event():
    from pcf.convergence import evaluate_convergence
    from pcf.profiles import PROFILES
    conv = evaluate_convergence(
        {"kore_id": "K-1", "uetr": "u-1"}, {"bank_acks": [{"id": 1, "status": "ACCP", "ack_at": "t"}]},
        PROFILES["default"])
    t = twin_mod.build_twin("u-1", conv)
    assert t.delivery_finality_vector["bankReceived"] == "PROVEN"
    assert t.next_expected_event in ("SETTLEMENT_FINAL", "RECONCILED")


def test_replay_detects_reconstruction_mismatch():
    rec = FlightRecorder("P-1")
    rec.record("CONVERGENCE_EVAL", {"vector": {"visible": "PROVEN"}}, actor="x")
    rebuilt, _ = twin_mod.replay_twin(rec)
    assert rebuilt.delivery_finality_vector["visible"] == "PROVEN"
    persisted = twin_mod.TransactionTwin("P-1")
    persisted.delivery_finality_vector = {"visible": "UNOBSERVED"}
    _, mismatch = twin_mod.replay_twin(rec, persisted)
    assert mismatch == "STATE_RECONSTRUCTION_MISMATCH"


def test_identifier_graph_and_hop_graph():
    g = twin_mod.IdentifierGraph()
    g.link("UETR-1", "GL-9", how="gl_response", evidence_ref="ev/1")
    assert g.resolve("UETR-1", target_field="GL-9") == "ev/1"
    hops = twin_mod.PaymentHopGraph(["SOURCE_BANK", "CORRESPONDENT_1", "DESTINATION_BANK"])
    hops.mark("SOURCE_BANK", "settled")
    hops.mark("CORRESPONDENT_1", "forwarded")
    assert hops.last_confirmed_hop == "CORRESPONDENT_1"
    assert hops.first_unconfirmed() == "DESTINATION_BANK"


def test_repair_state_and_return_lifecycle():
    assert twin_mod.classify_repair("REPAIR_QUEUE") == "PAYMENT_IN_REPAIR"
    assert twin_mod.classify_repair(None) is None
    rt = twin_mod.ReturnReversalTracker()
    assert rt.advance("P", "RETURN_REQUESTED")
    assert rt.advance("P", "RETURN_ACCEPTED")
    assert not rt.advance("P", "RETURN_REQUESTED")  # no backward step


def test_duplicate_guard_blocks_resubmission_when_ambiguous():
    g = twin_mod.GlobalDuplicateValueGuard()
    assert g.check(bank_accepted="UNOBSERVED", settlement_final="UNOBSERVED",
                   value_movement_observed=False, ambiguous_acceptance=True
                   )["decision"] == "MANUAL_REVIEW"
    assert g.check(bank_accepted="PROVEN", settlement_final="UNOBSERVED",
                   value_movement_observed=False, ambiguous_acceptance=False
                   )["decision"] == "DO_NOT_RESUBMIT"
    assert g.check(bank_accepted="REFUTED", settlement_final="UNOBSERVED",
                   value_movement_observed=False, ambiguous_acceptance=False
                   )["decision"] == "SAFE_TO_PROPOSE"


# -------------------------------------------------------- observer/supervisor

def test_observer_flags_claimed_final_without_convergence():
    obs = supervisor.AssuranceObserver()
    from pcf.convergence import evaluate_convergence, ConvergenceState
    from pcf.profiles import PROFILES
    conv = evaluate_convergence({"kore_id": "K", "uetr": "u"}, {}, PROFILES["default"])
    out = obs.observe(claimed_state="DELIVERY_FINAL", conv=conv)
    assert out["agreement"] is False
    assert any(f["type"] == "CLAIMED_FINAL_WITHOUT_CONVERGENCE" for f in out["findings"])


def test_supervisor_requests_missing_evidence_and_alerts_blind_agent():
    calls = {"ev": [], "alert": [], "case": []}
    sup = supervisor.AssuranceSupervisor(
        request_evidence=lambda **kw: calls["ev"].append(kw),
        open_case=lambda **kw: calls["case"].append(kw),
        alert=lambda **kw: calls["alert"].append(kw),
    )
    from pcf.convergence import evaluate_convergence
    from pcf.profiles import PROFILES
    conv = evaluate_convergence({"kore_id": "K", "uetr": "u"}, {}, PROFILES["default"])
    out = sup.sweep(conv=conv, holds=[], stale_evidence=[{"x": 1}],
                    agent_blind=True, capability_degraded=False,
                    open_unanswered_cases=0, protected=True)
    assert out["answers"]["AGENT_BLIND"] is True
    assert calls["ev"] and calls["alert"]
    assert any(a["kind"] == "REQUEST_EVIDENCE" for a in out["actions"])


# ------------------------------------------------------ certificate + drift

def test_certificate_requires_delivery_final_and_verifies():
    from pcf.convergence import evaluate_convergence, ConvergenceState
    from pcf.profiles import PROFILES
    conv = evaluate_convergence({"kore_id": "K", "uetr": "u"}, {}, PROFILES["default"])
    try:
        supervisor.mint_certificate(payment={}, conv=conv, proof={}, recorder_ref=None)
        assert False, "must not mint without DELIVERY_FINAL"
    except ValueError:
        pass
    conv.convergence_state = ConvergenceState.DELIVERY_FINAL
    cert = supervisor.mint_certificate(payment={"kore_id": "K"}, conv=conv,
                                       proof={"proofHash": "abc"}, recorder_ref={"headHash": "xyz"})
    assert supervisor.verify_certificate(cert)
    cert2 = dict(cert); cert2["amount"] = "tampered"
    assert not supervisor.verify_certificate(cert2)


def test_capability_change_and_schema_drift_detection():
    changes = supervisor.detect_capability_change(
        {"GL_ENTRY": "AVAILABLE_AUTHORISED", "HOLDS": "UNKNOWN"},
        {"GL_ENTRY": "AVAILABLE_SCOPE_MISSING", "HOLDS": "AVAILABLE_AUTHORISED"},
    )
    triggers = {c["trigger"] for c in changes}
    assert "EVIDENCE_ACCESS_REVOKED_OR_CHANGED" in triggers  # §61
    assert "BANK_CAPABILITY_CHANGED" in triggers             # §83
    drift = supervisor.detect_schema_drift(
        {"posting": "x"}, ["posting", "valueDate"])
    assert drift and drift["type"] == "BANK_SCHEMA_DRIFT"


def test_sla_root_cause_classification():
    assert supervisor.classify_sla_breach("settlementFinal->bankGlPosted") == "BANK_CORE"
    assert supervisor.classify_sla_breach("visible->available") == "BANK_CORE"
    assert supervisor.classify_sla_breach("unknown->thing") == "UNKNOWN"
