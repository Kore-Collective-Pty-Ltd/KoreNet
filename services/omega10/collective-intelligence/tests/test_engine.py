"""Tests for the engine pipeline, propose-only runbooks, and LICK signing."""

from __future__ import annotations

from cci.consensus import compute_consensus
from cci.engine import CollectiveEngine
from cci.models import (
    AgentProfile,
    CollectiveSnapshot,
    Proposal,
    Vote,
)
from cci.routing import route_capability
from cci.runbooks import (
    RB_CAPABILITY_ASSIGN,
    RB_COLLECTIVE_ESCALATE,
    build_proposals,
    propose_assignment,
    propose_escalation,
)


def _snapshot(agents, insights, proposal, votes, caps=None):
    return CollectiveSnapshot(
        agents=agents, insights=insights, proposals=[proposal], votes=votes
    )


def test_engine_produces_signed_report(
    settings, signer, agents, insights, proposal, votes
):
    engine = CollectiveEngine(settings, signer)
    snap = _snapshot(agents, insights, proposal, votes)
    report = engine.analyze(snap, "cid-1", capabilities=["forecast"])
    assert report.correlation_id == "cid-1"
    assert report.consensus and report.consensus[0].winning_option == "rail-a"
    assert report.clusters
    assert report.routes and report.routes[0].capability == "forecast"
    assert report.recommendations
    assert report.lick_signature is not None
    assert report.lick_signature["algorithm"] == "HMAC-SHA256"


def test_signature_verifies(settings, signer, agents, insights, proposal, votes):
    from cci.security import LickSignature

    engine = CollectiveEngine(settings, signer)
    snap = _snapshot(agents, insights, proposal, votes)
    report = engine.analyze(snap, "cid-2")
    signable = report.model_dump(mode="json", by_alias=True, exclude={"lick_signature"})
    sig = report.lick_signature
    assert signer.verify(
        signable,
        LickSignature(
            signature=sig["signature"],
            timestamp=sig["timestamp"],
            nonce=sig["nonce"],
            key_id=sig["keyId"],
        ),
    )


def test_escalation_proposed_for_non_decisive(settings):
    proposal = Proposal(id="p", topic="split", options=["x", "y"])
    agents = [
        AgentProfile(agentId="a", reputation=0.5),
        AgentProfile(agentId="b", reputation=0.5),
    ]
    votes = [
        Vote(proposalId="p", agentId="a", option="x", confidence=1.0),
        Vote(proposalId="p", agentId="b", option="y", confidence=1.0),
    ]
    result = compute_consensus(proposal, votes, [], agents, settings)
    proposal_rb = propose_escalation(result, "cid")
    assert proposal_rb is not None
    assert proposal_rb.runbook_id == RB_COLLECTIVE_ESCALATE
    assert (
        proposal_rb.confirmation_phrase
        == f"CONFIRM RUNBOOK EXECUTION: {RB_COLLECTIVE_ESCALATE}"
    )


def test_no_escalation_when_decisive(settings, proposal, votes, insights, agents):
    result = compute_consensus(proposal, votes, insights, agents, settings)
    # Strong consensus -> may be decisive; if so no escalation.
    rb = propose_escalation(result, "cid")
    if result.decisive:
        assert rb is None


def test_assignment_proposed_for_top_agent(settings, agents):
    route = route_capability("forecast", agents, settings)
    rb = propose_assignment(route, "cid")
    assert rb is not None
    assert rb.runbook_id == RB_CAPABILITY_ASSIGN
    assert rb.target == "oracle"


def test_build_proposals_combines(settings, agents):
    proposal = Proposal(id="p", topic="split", options=["x", "y"])
    votes = [
        Vote(proposalId="p", agentId=agents[0].agent_id, option="x", confidence=1.0),
        Vote(proposalId="p", agentId=agents[1].agent_id, option="y", confidence=1.0),
    ]
    result = compute_consensus(proposal, votes, [], agents, settings)
    route = route_capability("forecast", agents, settings)
    proposals = build_proposals([result], [route], "cid")
    ids = {p.runbook_id for p in proposals}
    assert RB_CAPABILITY_ASSIGN in ids
