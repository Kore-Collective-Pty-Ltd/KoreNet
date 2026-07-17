"""Tests for reputation-weighted consensus."""

from __future__ import annotations

from cci.consensus import compute_consensus
from cci.models import AgentProfile, Proposal, Vote


def test_higher_reputation_wins(settings, proposal, votes, insights, agents):
    result = compute_consensus(proposal, votes, insights, agents, settings)
    assert result.winning_option == "rail-a"
    # rail-a backed by two high-rep agents + supporting insights.
    top = next(o for o in result.options if o.option == "rail-a")
    assert top.weighted_score > 0
    assert "oracle" in top.supporting_agents


def test_consensus_strength_and_quorum_bounds(
    settings, proposal, votes, insights, agents
):
    result = compute_consensus(proposal, votes, insights, agents, settings)
    assert 0.0 <= result.consensus_strength <= 1.0
    assert 0.0 <= result.quorum <= 1.0


def test_dissent_captured(settings, proposal, votes, insights, agents):
    result = compute_consensus(proposal, votes, insights, agents, settings)
    # scribe voted rail-b (the losing option) -> dissenting.
    assert "scribe" in result.dissenting_agents


def test_tie_is_not_decisive(settings):
    proposal = Proposal(id="p2", topic="tie", options=["x", "y"])
    agents = [
        AgentProfile(agentId="a", reputation=0.5),
        AgentProfile(agentId="b", reputation=0.5),
    ]
    votes = [
        Vote(proposalId="p2", agentId="a", option="x", confidence=1.0),
        Vote(proposalId="p2", agentId="b", option="y", confidence=1.0),
    ]
    result = compute_consensus(proposal, votes, [], agents, settings)
    assert result.consensus_strength == 0.0
    assert result.decisive is False


def test_unknown_default_reputation(settings, proposal):
    # No profiles -> default reputation used, still produces a result.
    votes = [Vote(proposalId="p1", agentId="ghost", option="rail-a", confidence=1.0)]
    result = compute_consensus(proposal, votes, [], [], settings)
    assert result.winning_option == "rail-a"
    assert result.quorum > 0


def test_empty_proposal_no_winner(settings):
    proposal = Proposal(id="empty", topic="none", options=[])
    result = compute_consensus(proposal, [], [], [], settings)
    assert result.winning_option is None
    assert result.decisive is False
