"""Capability-based agent routing.

Ranks agents for a requested capability. Score is deterministic:
    score = capability_match * (0.6*reputation + 0.4*availability)
where capability_match is 1.0 for an exact/substring capability hit (else 0),
and availability decays with the agent's active-task load. Agents with no
capability match are excluded. Ties break by reputation then agentId.
"""

from __future__ import annotations

from typing import List

from .config import Settings
from .models import AgentProfile, CapabilityRoute, RankedAgent


def _clamp(value: float, default: float) -> float:
    try:
        v = float(value)
    except (TypeError, ValueError):
        return default
    return max(0.0, min(1.0, v))


def _capability_match(agent: AgentProfile, capability: str) -> float:
    cap = capability.strip().lower()
    if not cap:
        return 0.0
    for c in agent.capabilities:
        cl = c.strip().lower()
        if cl == cap:
            return 1.0
        if cap in cl or cl in cap:
            return 0.75
    return 0.0


def _availability(active_tasks: int) -> float:
    # Simple monotonic decay: 0 tasks -> 1.0, saturates toward 0.
    if active_tasks <= 0:
        return 1.0
    return 1.0 / (1.0 + float(active_tasks))


def route_capability(
    capability: str,
    agents: List[AgentProfile],
    settings: Settings,
    top_n: int = 5,
) -> CapabilityRoute:
    ranked: List[RankedAgent] = []
    for agent in agents:
        match = _capability_match(agent, capability)
        if match <= 0.0:
            continue
        rep = _clamp(agent.reputation, settings.default_reputation)
        avail = _availability(agent.active_tasks)
        score = match * (0.6 * rep + 0.4 * avail)
        ranked.append(
            RankedAgent(
                agentId=agent.agent_id,
                score=round(score, 6),
                reputation=round(rep, 6),
                activeTasks=agent.active_tasks,
            )
        )

    ranked.sort(key=lambda r: (r.score, r.reputation, r.agent_id), reverse=True)
    return CapabilityRoute(capability=capability, rankedAgents=ranked[: max(1, top_n)])
