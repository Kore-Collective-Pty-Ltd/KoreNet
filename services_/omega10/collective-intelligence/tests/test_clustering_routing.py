"""Tests for insight clustering and capability routing."""

from __future__ import annotations

from cci.clustering import cluster_insights
from cci.models import AgentProfile, Insight, Stance
from cci.routing import route_capability


def test_cluster_groups_by_topic(settings, insights, agents):
    clusters = cluster_insights(insights, agents, settings)
    assert len(clusters) == 1
    cluster = clusters[0]
    assert cluster.topic == "routing-strategy"
    assert cluster.size == 3
    assert cluster.dominant_stance == Stance.SUPPORT
    assert set(cluster.agent_ids) == {"oracle", "sentinel", "scribe"}
    assert 0.0 <= cluster.mean_confidence <= 1.0


def test_cluster_synthesises_highest_confidence(settings, agents):
    insights = [
        Insight(
            id="a",
            agentId="oracle",
            topic="t",
            statement="strong claim",
            stance=Stance.SUPPORT,
            confidence=0.95,
        ),
        Insight(
            id="b",
            agentId="scribe",
            topic="t",
            statement="weak claim",
            stance=Stance.SUPPORT,
            confidence=0.3,
        ),
    ]
    clusters = cluster_insights(insights, agents, settings)
    assert "strong claim" in clusters[0].synthesized_statement


def test_route_ranks_by_capability_and_reputation(settings, agents):
    route = route_capability("forecast", agents, settings)
    assert route.capability == "forecast"
    assert route.ranked_agents
    # oracle (rep 0.9, no load) should outrank rookie (rep 0.2, load 3).
    assert route.ranked_agents[0].agent_id == "oracle"
    ids = [r.agent_id for r in route.ranked_agents]
    assert "sentinel" not in ids  # no forecast capability


def test_route_excludes_non_matching(settings, agents):
    route = route_capability("security", agents, settings)
    ids = [r.agent_id for r in route.ranked_agents]
    assert ids == ["sentinel"]


def test_route_empty_when_no_match(settings, agents):
    route = route_capability("quantum-teleport", agents, settings)
    assert route.ranked_agents == []


def test_load_penalises_score(settings):
    agents = [
        AgentProfile(
            agentId="busy", capabilities=["x"], reputation=0.9, activeTasks=10
        ),
        AgentProfile(agentId="free", capabilities=["x"], reputation=0.9, activeTasks=0),
    ]
    route = route_capability("x", agents, settings)
    assert route.ranked_agents[0].agent_id == "free"
