"""K-ALEF feedback + outcome verification tests (§5 reward protection)."""

import models
import registry
import store as storemod
from events import EventPublisher
from feedback import FeedbackPipeline


def _mk():
    s = storemod.MemoryStore()
    p = EventPublisher(service="kalef-test", version="0.0.0")
    reg = registry.AgentRegistry(s, p)
    pipe = FeedbackPipeline(s, p)
    return s, p, reg, pipe


def _agent(reg, aid="agent-1", domains=None):
    reg.register(models.AgentRegisterRequest(
        agentId=aid, agentName=aid, agentRole="ops",
        agentOwner="korenet", actor="test", domains=domains or [],
    ))
    reg.activate(aid, "ops")


def test_self_attested_success_is_not_positive_reinforcement():
    _, _, reg, pipe = _mk()
    _agent(reg)
    out = pipe.report_outcome(models.OutcomeReportRequest(
        agentId="agent-1", outcomeClass="VERIFIED_SUCCESS",
        subjectRef="task-1", verifier="agent-1",  # circular
        evidenceRefs=["ev-1"], reportedBy="agent-1",
    ))
    assert out["verified"] is False
    assert "circular" in out["verificationReason"]
    assert out["reinforcement"] == "NONE"


def test_verified_success_needs_evidence_and_verifier():
    _, _, reg, pipe = _mk()
    _agent(reg)
    no_ev = pipe.report_outcome(models.OutcomeReportRequest(
        agentId="agent-1", outcomeClass="VERIFIED_SUCCESS",
        subjectRef="t", verificationMethod="build_test_deploy_evidence",
        verifier="ci-pipeline", reportedBy="ci",
    ))
    assert no_ev["verified"] is False
    ok = pipe.report_outcome(models.OutcomeReportRequest(
        agentId="agent-1", outcomeClass="VERIFIED_SUCCESS",
        subjectRef="t", verificationMethod="build_test_deploy_evidence",
        evidenceRefs=["pipeline-run-123"], verifier="ci-pipeline",
        reportedBy="ci",
    ))
    assert ok["verified"] is True
    assert ok["reinforcement"] == "POSITIVE"


def test_financial_domain_rejects_human_attestation_only():
    _, _, reg, pipe = _mk()
    _agent(reg, domains=["settlement"])
    out = pipe.report_outcome(models.OutcomeReportRequest(
        agentId="agent-1", outcomeClass="VERIFIED_SUCCESS",
        subjectRef="settle-9", verificationMethod="human_attestation",
        evidenceRefs=["note"], verifier="operator", reportedBy="op",
    ))
    assert out["verified"] is False
    assert out["verificationReason"] == "financial_domain_requires_external_authority"
    ext = pipe.report_outcome(models.OutcomeReportRequest(
        agentId="agent-1", outcomeClass="VERIFIED_SUCCESS",
        subjectRef="settle-9",
        verificationMethod="external_settlement_evidence",
        evidenceRefs=["bank-confirmation-77"], verifier="fnb-rail-agent",
        reportedBy="rail",
    ))
    assert ext["verified"] is True


def test_negative_outcomes_always_count():
    _, _, reg, pipe = _mk()
    _agent(reg)
    out = pipe.report_outcome(models.OutcomeReportRequest(
        agentId="agent-1", outcomeClass="TOOL_FAILURE",
        subjectRef="t", reportedBy="telemetry",
    ))
    assert out["verified"] is True
    assert out["reinforcement"] == "NEGATIVE"


def test_idempotent_outcome_submission():
    _, _, reg, pipe = _mk()
    _agent(reg)
    req = models.OutcomeReportRequest(
        agentId="agent-1", outcomeClass="VERIFIED_FAILURE",
        subjectRef="t", reportedBy="ci", idempotencyKey="k-1",
    )
    a = pipe.report_outcome(req)
    b = pipe.report_outcome(req)
    assert a["id"] == b["id"]


def test_feedback_classification_and_status():
    _, _, reg, pipe = _mk()
    _agent(reg)
    doc = pipe.submit_feedback(models.FeedbackSubmitRequest(
        agentId="agent-1", channel="teams_card", sentiment="INCORRECT",
        subjectRef="s", submittedBy="user-1",
    ))
    assert doc["status"] == "CLASSIFIED"
    assert doc["classifiedOutcome"] == "INCORRECT_RESPONSE"


def test_identical_burst_quarantine():
    _, _, reg, pipe = _mk()
    _agent(reg)
    last = None
    for _ in range(11):
        last = pipe.submit_feedback(models.FeedbackSubmitRequest(
            agentId="agent-1", channel="user_rating", sentiment="HELPFUL",
            detail="same", submittedBy="spammer",
        ))
    assert last["status"] == "REJECTED_POISONING"
