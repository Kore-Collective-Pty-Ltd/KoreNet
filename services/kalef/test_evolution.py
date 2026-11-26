"""K-ALEF improvement pipeline tests (§8 gated lifecycle)."""

import pytest

import evolution as evo
import models
import store as storemod
from events import EventPublisher


def _mk():
    s = storemod.MemoryStore()
    p = EventPublisher(service="kalef-test", version="0.0.0")
    return evo.ImprovementPipeline(s, p)


def _candidate(**kw):
    kw.setdefault("candidateDiff", {"prompt": "better"})
    return models.ImprovementCandidateRequest(
        kind="task_prompt", title="t", gapDescription="gap",
        actor="test", **kw,
    )


def test_forbidden_field_rejected():
    pipe = _mk()
    with pytest.raises(evo.TransitionDenied):
        pipe.propose(_candidate(candidateDiff={"executionPermissions": ["admin"]}))
    with pytest.raises(evo.TransitionDenied):
        pipe.propose(_candidate(
            candidateDiff={"nested": {"tools": ["new-tool"]}}))


def test_pipeline_advances_one_stage_at_a_time():
    pipe = _mk()
    doc = pipe.propose(_candidate())
    with pytest.raises(evo.TransitionDenied):
        pipe.transition(doc["id"], models.ImprovementTransitionRequest(
            toStage="CONTROLLED_DEPLOYMENT", actor="ops"))
    doc = pipe.transition(doc["id"], models.ImprovementTransitionRequest(
        toStage="RISK_ASSESSMENT", actor="ops", evidenceRefs=["risk-1"]))
    assert doc["stage"] == "RISK_ASSESSMENT"


def test_approval_gate_requires_ref():
    pipe = _mk()
    doc = pipe.propose(_candidate(simulationOnly=False))
    for stage in ("RISK_ASSESSMENT", "ISOLATED_TESTING", "REGRESSION_TESTING"):
        doc = pipe.transition(doc["id"], models.ImprovementTransitionRequest(
            toStage=stage, actor="ops", evidenceRefs=["e"]))
    with pytest.raises(evo.TransitionDenied):
        pipe.transition(doc["id"], models.ImprovementTransitionRequest(
            toStage="APPROVAL_GATE", actor="ops"))
    doc = pipe.transition(doc["id"], models.ImprovementTransitionRequest(
        toStage="APPROVAL_GATE", actor="ops", approvalRef="apr-1"))
    assert doc["stage"] == "APPROVAL_GATE"


def test_simulation_only_never_deploys():
    pipe = _mk()
    doc = pipe.propose(_candidate(simulationOnly=True))
    for stage in ("RISK_ASSESSMENT", "ISOLATED_TESTING", "REGRESSION_TESTING"):
        doc = pipe.transition(doc["id"], models.ImprovementTransitionRequest(
            toStage=stage, actor="ops", evidenceRefs=["e"]))
    doc = pipe.transition(doc["id"], models.ImprovementTransitionRequest(
        toStage="APPROVAL_GATE", actor="ops", approvalRef="apr-1"))
    with pytest.raises(evo.TransitionDenied):
        pipe.transition(doc["id"], models.ImprovementTransitionRequest(
            toStage="CONTROLLED_DEPLOYMENT", actor="ops", approvalRef="apr-1"))


def test_full_pipeline_to_certified():
    pipe = _mk()
    doc = pipe.propose(_candidate(simulationOnly=False))
    transitions = [
        ("RISK_ASSESSMENT", {"evidenceRefs": ["risk"]}),
        ("ISOLATED_TESTING", {"evidenceRefs": ["iso"]}),
        ("REGRESSION_TESTING", {"evidenceRefs": ["reg"]}),
        ("APPROVAL_GATE", {"approvalRef": "apr-9"}),
        ("CONTROLLED_DEPLOYMENT", {"approvalRef": "apr-9"}),
        ("PERFORMANCE_MEASUREMENT", {}),
        ("MQSGA_VERIFICATION", {"evidenceRefs": ["mqsga-cert-1"]}),
    ]
    for stage, kw in transitions:
        doc = pipe.transition(doc["id"], models.ImprovementTransitionRequest(
            toStage=stage, actor="ops", **kw))
    assert doc["stage"] == "CERTIFIED"
    assert doc["mqsgaEvidenceRef"] == "mqsga-cert-1"


def test_rollback_from_deployed():
    pipe = _mk()
    doc = pipe.propose(_candidate(simulationOnly=False))
    for stage, kw in [
        ("RISK_ASSESSMENT", {"evidenceRefs": ["r"]}),
        ("ISOLATED_TESTING", {"evidenceRefs": ["i"]}),
        ("REGRESSION_TESTING", {"evidenceRefs": ["g"]}),
        ("APPROVAL_GATE", {"approvalRef": "a"}),
        ("CONTROLLED_DEPLOYMENT", {"approvalRef": "a"}),
    ]:
        doc = pipe.transition(doc["id"], models.ImprovementTransitionRequest(
            toStage=stage, actor="ops", **kw))
    out = pipe.rollback(doc["id"], "ops", "regression found")
    assert out["stage"] == "ROLLED_BACK"
