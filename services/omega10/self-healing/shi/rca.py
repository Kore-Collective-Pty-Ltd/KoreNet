"""Root-cause correlation.

Correlates service health, metric anomalies, and event-flow findings into
ranked root-cause findings. Deterministic, explainable heuristics:

  * CRASH_LOOP          — a service exceeding the restart threshold.
  * FAILED_ROLLOUT      — a FAILED/STALLED rollout.
  * RESOURCE_SATURATION — CPU/memory saturation penalties.
  * DEPENDENCY_CASCADE  — an unhealthy dependency depended on by other
                          unhealthy services (root = the dependency).
  * NODE_PRESSURE       — multiple unhealthy services on the same node.
  * EVENT_SILENCE       — a topic past its staleness threshold.
  * LATENCY_REGRESSION  — latency SLO breach / latency anomaly.
"""

from __future__ import annotations

from collections import defaultdict
from typing import Dict, List

from .models import (
    Anomaly,
    EventFlowFinding,
    HealthState,
    PlatformSnapshot,
    RolloutStatus,
    RootCauseCategory,
    RootCauseFinding,
    ServiceHealth,
)

_UNHEALTHY_STATES = {HealthState.UNHEALTHY, HealthState.CRITICAL}


class RootCauseAnalyzer:
    def analyze(
        self,
        snapshot: PlatformSnapshot,
        service_health: List[ServiceHealth],
        anomalies: List[Anomaly],
        event_flows: List[EventFlowFinding],
    ) -> List[RootCauseFinding]:
        findings: List[RootCauseFinding] = []
        health_by_name = {h.name: h for h in service_health}
        unhealthy = {h.name for h in service_health if h.state in _UNHEALTHY_STATES}
        deps_by_name: Dict[str, List[str]] = {
            s.name: list(s.dependencies) for s in snapshot.services
        }
        node_by_name: Dict[str, str] = {
            s.name: (s.node or "") for s in snapshot.services
        }
        seq = 0

        def fid() -> str:
            nonlocal seq
            seq += 1
            return f"RC-{seq:04d}"

        # 1) Dependency cascade — find unhealthy dependencies that other
        # unhealthy services depend on (the dependency is the likely root).
        dependents: Dict[str, List[str]] = defaultdict(list)
        for svc, deps in deps_by_name.items():
            for dep in deps:
                dependents[dep].append(svc)
        cascade_roots = set()
        for dep, callers in dependents.items():
            if dep in unhealthy:
                affected_unhealthy = [c for c in callers if c in unhealthy]
                if affected_unhealthy:
                    cascade_roots.add(dep)
                    findings.append(
                        RootCauseFinding(
                            findingId=fid(),
                            category=RootCauseCategory.DEPENDENCY_CASCADE,
                            summary=(
                                f"Unhealthy dependency '{dep}' is impacting "
                                f"{len(affected_unhealthy)} dependent service(s)."
                            ),
                            affectedServices=sorted({dep, *affected_unhealthy}),
                            confidence=0.8,
                            evidence=[
                                f"{dep} state={health_by_name[dep].state.value}",
                                f"dependents affected: {', '.join(sorted(affected_unhealthy))}",
                            ],
                        )
                    )

        # 2) Crash loops (skip those already explained as a cascade root's leaf).
        for h in service_health:
            if h.crash_looping:
                findings.append(
                    RootCauseFinding(
                        findingId=fid(),
                        category=RootCauseCategory.CRASH_LOOP,
                        summary=f"Service '{h.name}' is crash-looping.",
                        affectedServices=[h.name],
                        confidence=0.9,
                        evidence=[r.detail for r in h.reasons if "restart" in r.factor],
                    )
                )

        # 3) Failed / stalled rollouts.
        for h in service_health:
            if h.rollout_status in (RolloutStatus.FAILED, RolloutStatus.STALLED):
                findings.append(
                    RootCauseFinding(
                        findingId=fid(),
                        category=RootCauseCategory.FAILED_ROLLOUT,
                        summary=f"Service '{h.name}' rollout {h.rollout_status.value}.",
                        affectedServices=[h.name],
                        confidence=0.85,
                        evidence=[f"rolloutStatus={h.rollout_status.value}"],
                    )
                )

        # 4) Resource saturation.
        for h in service_health:
            sat = [r for r in h.reasons if "saturation" in r.factor]
            if sat:
                findings.append(
                    RootCauseFinding(
                        findingId=fid(),
                        category=RootCauseCategory.RESOURCE_SATURATION,
                        summary=f"Service '{h.name}' is resource-saturated.",
                        affectedServices=[h.name],
                        confidence=0.7,
                        evidence=[r.detail for r in sat],
                    )
                )

        # 5) Node pressure — >=2 unhealthy services sharing a node.
        by_node: Dict[str, List[str]] = defaultdict(list)
        for name in unhealthy:
            node = node_by_name.get(name) or ""
            if node:
                by_node[node].append(name)
        for node, names in by_node.items():
            if len(names) >= 2:
                findings.append(
                    RootCauseFinding(
                        findingId=fid(),
                        category=RootCauseCategory.NODE_PRESSURE,
                        summary=(
                            f"{len(names)} unhealthy services share node '{node}' "
                            "— possible node pressure or a node-level fault."
                        ),
                        affectedServices=sorted(names),
                        confidence=0.65,
                        evidence=[
                            f"node={node}",
                            f"services={', '.join(sorted(names))}",
                        ],
                    )
                )

        # 6) Event silence.
        for ef in event_flows:
            if ef.silent:
                findings.append(
                    RootCauseFinding(
                        findingId=fid(),
                        category=RootCauseCategory.EVENT_SILENCE,
                        summary=f"Topic '{ef.topic}' is silent ({ef.last_message_age_seconds}s).",
                        affectedServices=[],
                        confidence=0.75,
                        evidence=[ef.detail],
                    )
                )

        # 7) Latency regression from anomalies.
        latency_anoms = [a for a in anomalies if "latency" in a.metric.lower()]
        for a in latency_anoms:
            findings.append(
                RootCauseFinding(
                    findingId=fid(),
                    category=RootCauseCategory.LATENCY_REGRESSION,
                    summary=f"Latency anomaly on '{a.service}' ({a.metric}).",
                    affectedServices=[a.service],
                    confidence=0.6,
                    evidence=[
                        f"value={a.value} baseline={a.baseline} z={a.z_score} {a.direction.value}"
                    ],
                )
            )

        findings.sort(key=lambda f: f.confidence, reverse=True)
        return findings
