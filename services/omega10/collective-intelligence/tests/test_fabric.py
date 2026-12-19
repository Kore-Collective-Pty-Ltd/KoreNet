"""Tests for the Collective Intelligence Fabric (OMP-W011): agent digital
twins, topic signals, and propose-only predictive ops."""

from __future__ import annotations

from cci.engine import CollectiveEngine
from cci.fabric import (
    build_fabric,
    build_predictive_signals,
    build_topic_signals,
    build_twins,
)
from cci.models import (
    AgentProfile,
    CollectiveSnapshot,
    Insight,
    PredictiveKind,
    Stance,
    TwinState,
)


def _snapshot(agents, insights, proposals=None, votes=None):
    return CollectiveSnapshot(
        agents=agents,
        insights=insights,
        proposals=proposals or [],
        votes=votes or [],
    )


def _report(snapshot, settings, signer, cid="cid-fab"):
    return CollectiveEngine(settings, signer).analyze(snapshot, cid)


# --------------------------------------------------------------------------
# Digital twins
# --------------------------------------------------------------------------
def test_twins_cover_every_agent(settings, agents, insights):
    twins = build_twins(agents, insights, settings)
    assert {t.agent_id for t in twins} == {a.agent_id for a in agents}


def test_twin_states_reflect_load_and_observation(settings):
    agents = [
        AgentProfile(agentId="busy", activeTasks=8),
        AgentProfile(agentId="warm", activeTasks=4),
        AgentProfile(agentId="calm", activeTasks=1),
        AgentProfile(agentId="ghost", activeTasks=0),
    ]
    insights = [
        Insight(id="i1", agentId="calm", topic="t", confidence=0.9),
    ]
    twins = {t.agent_id: t for t in build_twins(agents, insights, settings)}
    assert twins["busy"].state == TwinState.DEGRADED
    assert twins["warm"].state == TwinState.STRESSED
    assert twins["calm"].state == TwinState.ACTIVE
    assert twins["ghost"].state == TwinState.BLIND


def test_blind_agent_has_zero_twin_confidence_and_unobserved_grade(settings):
    agents = [AgentProfile(agentId="ghost", reputation=0.9)]
    twins = build_twins(agents, [], settings)
    assert len(twins) == 1
    assert twins[0].state == TwinState.BLIND
    assert twins[0].twin_confidence == 0.0
    assert twins[0].evidence_grade == "UNOBSERVED"
    assert twins[0].insight_count == 0


def test_twin_dissent_count_and_evidence_grade(settings):
    agents = [AgentProfile(agentId="a", reputation=0.9)]
    insights = [
        Insight(id="i1", agentId="a", topic="t", stance=Stance.SUPPORT,
                confidence=0.9),
        Insight(id="i2", agentId="a", topic="t", stance=Stance.OPPOSE,
                confidence=0.8),
        Insight(id="i3", agentId="a", topic="t", stance=Stance.OPPOSE,
                confidence=0.7),
    ]
    twin = build_twins(agents, insights, settings)[0]
    assert twin.dissent_count == 2
    assert twin.insight_count == 3
    assert twin.evidence_grade == "HIGH"
    assert 0.0 < twin.twin_confidence <= 1.0


# --------------------------------------------------------------------------
# Topic signals
# --------------------------------------------------------------------------
def test_topic_signals_aggregate_insights_and_consensus(
    settings, agents, insights, proposal, votes, signer
):
    snap = _snapshot(agents, insights, [proposal], votes)
    report = _report(snap, settings, signer)
    signals = build_topic_signals(snap, report, settings)
    assert len(signals) == 1
    sig = signals[0]
    assert sig.topic == "routing-strategy"
    assert sig.insight_count == 3
    assert sig.agent_count == 3
    assert sig.dominant_stance == Stance.SUPPORT
    assert 0.0 <= sig.dissent_ratio <= 1.0
    assert 0.0 <= sig.risk_score <= 1.0
    assert sig.decisive is not None
    assert sig.winning_option == "rail-a"


def test_topic_signal_for_proposal_without_insights(settings, signer):
    from cci.models import Proposal, Vote

    snap = _snapshot([], [], [Proposal(id="p", topic="orphan", options=["x"])],
                     [Vote(proposalId="p", agentId="a", option="x")])
    report = _report(snap, settings, signer)
    signals = build_topic_signals(snap, report, settings)
    assert any(s.topic == "orphan" and s.insight_count == 0 for s in signals)


def test_empty_snapshot_fails_closed(settings, signer):
    snap = _snapshot([], [])
    report = _report(snap, settings, signer)
    assert build_topic_signals(snap, report, settings) == []
    assert build_twins([], [], settings) == []


# --------------------------------------------------------------------------
# Predictive ops signals
# --------------------------------------------------------------------------
def test_predictive_signals_for_non_decisive_consensus(settings, signer):
    from cci.models import Proposal, Vote

    agents = [AgentProfile(agentId="a", reputation=0.5),
              AgentProfile(agentId="b", reputation=0.5)]
    proposal = Proposal(id="p", topic="split", options=["x", "y"])
    votes = [
        Vote(proposalId="p", agentId="a", option="x", confidence=1.0),
        Vote(proposalId="p", agentId="b", option="y", confidence=1.0),
    ]
    snap = _snapshot(agents, [], [proposal], votes)
    report = _report(snap, settings, signer)
    signals = build_predictive_signals(snap, report, build_twins(agents, [], settings), settings)
    kinds = {s.kind for s in signals}
    assert PredictiveKind.ESCALATION_LIKELY in kinds
    esc = next(s for s in signals if s.kind == PredictiveKind.ESCALATION_LIKELY)
    assert esc.subject == "p"
    assert esc.recommended_action  # propose-only, always carries guidance
    assert all(0.0 <= s.confidence <= 1.0 for s in signals)


def test_dissent_risk_signal_on_conflicted_topic(settings, signer):
    insights = [
        Insight(id="i1", agentId="a", topic="corridor", stance=Stance.SUPPORT,
                confidence=0.9),
        Insight(id="i2", agentId="b", topic="corridor", stance=Stance.OPPOSE,
                confidence=0.9),
    ]
    agents = [AgentProfile(agentId="a"), AgentProfile(agentId="b")]
    snap = _snapshot(agents, insights)
    report = _report(snap, settings, signer)
    signals = build_predictive_signals(
        snap, report, build_twins(agents, insights, settings), settings
    )
    dissent = [s for s in signals if s.kind == PredictiveKind.DISSENT_RISK]
    assert dissent and dissent[0].subject == "corridor"


def test_capacity_and_observability_signals(settings, signer):
    agents = [
        AgentProfile(agentId="hot", activeTasks=8, reputation=0.9),
        AgentProfile(agentId="ghost", reputation=0.9),
    ]
    snap = _snapshot(agents, [])
    report = _report(snap, settings, signer)
    twins = build_twins(agents, [], settings)
    signals = build_predictive_signals(snap, report, twins, settings)
    kinds = {s.kind for s in signals}
    assert PredictiveKind.CAPACITY_DEGRADATION in kinds
    assert PredictiveKind.OBSERVABILITY_GAP in kinds
    cap = next(s for s in signals if s.kind == PredictiveKind.CAPACITY_DEGRADATION)
    assert cap.subject == "hot"
    gap = next(s for s in signals if s.kind == PredictiveKind.OBSERVABILITY_GAP)
    assert gap.subject == "ghost"


def test_low_reputation_blind_agent_not_flagged(settings, signer):
    agents = [AgentProfile(agentId="nobody", reputation=0.1)]
    snap = _snapshot(agents, [])
    report = _report(snap, settings, signer)
    twins = build_twins(agents, [], settings)
    signals = build_predictive_signals(snap, report, twins, settings)
    assert not any(s.kind == PredictiveKind.OBSERVABILITY_GAP for s in signals)


# --------------------------------------------------------------------------
# Fabric report
# --------------------------------------------------------------------------
def test_build_fabric_unified_report(settings, signer, agents, insights,
                                     proposal, votes):
    snap = _snapshot(agents, insights, [proposal], votes)
    report = _report(snap, settings, signer, cid="cid-fabric")
    fabric = build_fabric(snap, report, "cid-fabric", settings)
    assert fabric.correlation_id == "cid-fabric"
    assert fabric.agent_count == 4
    assert fabric.insight_count == 3
    assert len(fabric.twins) == 4
    assert fabric.topic_signals
    assert fabric.predictive_signals  # non-decisive or quorum signals expected
    assert "rookie" in fabric.blind_spots or fabric.blind_spots == []
    assert 0.0 <= fabric.overall_risk <= 1.0


def test_fabric_report_serializes_and_signs(settings, signer, agents, insights,
                                            proposal, votes):
    snap = _snapshot(agents, insights, [proposal], votes)
    report = _report(snap, settings, signer)
    fabric = build_fabric(snap, report, "cid-sign", settings)
    payload = fabric.model_dump(mode="json", by_alias=True)
    payload["lickSignature"] = signer.sign(payload).to_dict()
    assert payload["lickSignature"]["algorithm"] == "HMAC-SHA256"
    # Round-trip through model validation to prove aliasing is consistent.
    reparsed = type(fabric).model_validate(payload)
    assert reparsed.correlation_id == "cid-sign"
    assert len(reparsed.predictive_signals) == len(fabric.predictive_signals)


def test_fabric_empty_snapshot_is_empty_not_fabricated(settings, signer):
    snap = _snapshot([], [])
    report = _report(snap, settings, signer)
    fabric = build_fabric(snap, report, "cid-empty", settings)
    assert fabric.agent_count == 0
    assert fabric.insight_count == 0
    assert fabric.twins == []
    assert fabric.topic_signals == []
    assert fabric.predictive_signals == []
    assert fabric.overall_risk == 0.0
