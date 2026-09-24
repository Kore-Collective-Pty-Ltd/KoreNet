"""Insight clustering and synthesis.

Groups insights by topic (case-insensitive) and, for each cluster, computes the
mean confidence, the dominant stance (reputation-weighted), the contributing
agents, and a synthesised statement. Deterministic; no external model calls.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Dict, List

from .config import Settings
from .models import AgentProfile, Insight, InsightCluster, Stance


def _clamp(value: float, default: float) -> float:
    try:
        v = float(value)
    except (TypeError, ValueError):
        return default
    return max(0.0, min(1.0, v))


def cluster_insights(
    insights: List[Insight],
    agents: List[AgentProfile],
    settings: Settings,
) -> List[InsightCluster]:
    rep = {
        a.agent_id: _clamp(a.reputation, settings.default_reputation) for a in agents
    }
    default_rep = settings.default_reputation

    by_topic: Dict[str, List[Insight]] = defaultdict(list)
    for ins in insights:
        by_topic[ins.topic.strip()].append(ins)

    clusters: List[InsightCluster] = []
    for topic, group in by_topic.items():
        if not group:
            continue
        mean_conf = sum(_clamp(i.confidence, 0.5) for i in group) / len(group)

        # Reputation-weighted stance tally.
        stance_weight: Dict[Stance, float] = defaultdict(float)
        for ins in group:
            w = rep.get(ins.agent_id, default_rep) * _clamp(ins.confidence, 0.5)
            stance_weight[ins.stance] += w
        dominant = max(stance_weight.items(), key=lambda kv: (kv[1], kv[0].value))[0]

        agent_ids = sorted({i.agent_id for i in group})

        # Synthesise: highest-confidence supporting statement for the dominant
        # stance, else the highest-confidence statement overall.
        candidates = [i for i in group if i.stance == dominant and i.statement.strip()]
        if not candidates:
            candidates = [i for i in group if i.statement.strip()]
        if candidates:
            best = max(candidates, key=lambda i: _clamp(i.confidence, 0.5))
            synthesized = (
                f"{len(agent_ids)} agent(s) {dominant.value.lower()} on '{topic}': "
                f"{best.statement.strip()}"
            )
        else:
            synthesized = (
                f"{len(agent_ids)} agent(s) {dominant.value.lower()} on '{topic}'."
            )

        clusters.append(
            InsightCluster(
                topic=topic,
                size=len(group),
                meanConfidence=round(mean_conf, 6),
                dominantStance=dominant,
                agentIds=agent_ids,
                synthesizedStatement=synthesized,
            )
        )

    clusters.sort(key=lambda c: (c.size, c.mean_confidence, c.topic), reverse=True)
    return clusters
