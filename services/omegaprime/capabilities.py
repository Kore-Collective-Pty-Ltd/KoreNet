"""KUAO capability matching (directive §4.1–4.3).

Ranks execution candidates for a task against the durable agent capability
registry (prime.AgentCapabilities — fleet agents) and the live kernel worker
registry (prime.Workers — omegaprime executors). Matching is advisory metadata:
it records *who should* take work; it never grants authority. Delegation to a
fleet agent is delivered as an auditable event + mission assignment, and actual
execution remains subject to that agent's own gates.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional

AUTONOMY_ORDER = {"A0": 0, "A1": 1, "A2": 2, "A3": 3, "A4": 4, "A5": 5}


def autonomy_at_most(level: str, ceiling: str) -> bool:
    return AUTONOMY_ORDER.get(level, -1) <= AUTONOMY_ORDER.get(ceiling, -1)


def _score(work_type: Optional[str], tags: List[str],
           skills: List[str], work_types: List[str]) -> int:
    score = 0
    if work_type:
        if work_type in work_types:
            score += 10
        elif work_type in skills:
            score += 5
    score += sum(2 for t in tags if t in skills or t in work_types)
    return score


def match_candidates(store: Any, work_type: Optional[str] = None,
                     required_tags: Optional[List[str]] = None,
                     min_autonomy: Optional[str] = None,
                     kind: Optional[str] = None) -> List[Dict[str, Any]]:
    """Ranked candidates for a task. Deterministic, auditable scoring."""
    tags = required_tags or []
    out: List[Dict[str, Any]] = []

    if kind in (None, "worker"):
        for w in store.list_workers():
            if w.get("status") != "ACTIVE":
                continue
            caps = w.get("capabilityTags") or []
            score = _score(work_type, tags, caps, caps)
            if score > 0 or (not work_type and not tags):
                out.append({
                    "candidateId": w["workerId"], "kind": "worker",
                    "displayName": w["workerId"],
                    "matchedSkills": caps, "score": score,
                    "lastHeartbeatAt": w.get("lastHeartbeatAt"),
                })

    if kind in (None, "agent", "fleet-agent"):
        for a in store.list_capabilities(status="ACTIVE"):
            if kind and a.get("agentKind") != kind and kind != "fleet-agent":
                continue
            if min_autonomy and not autonomy_at_most(
                    min_autonomy, a.get("maxAutonomy", "A0")):
                continue
            score = _score(work_type, tags, a.get("skills") or [],
                           a.get("workTypes") or [])
            if score > 0 or (not work_type and not tags):
                out.append({
                    "candidateId": a["agentId"], "kind": "agent",
                    "displayName": a.get("displayName") or a["agentId"],
                    "agentKind": a.get("agentKind"),
                    "maxAutonomy": a.get("maxAutonomy"),
                    "matchedSkills": a.get("skills") or [],
                    "score": score,
                })

    out.sort(key=lambda c: (-c["score"], c["candidateId"]))
    return out
