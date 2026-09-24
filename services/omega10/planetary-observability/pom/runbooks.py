"""PROPOSE-ONLY runbook + recommendation planner.

POM never executes anything. It emits `RunbookProposal` objects carrying the
exact confirmation phrase a human operator must supply to the runbook-executor
(which independently enforces the confirmation gate + PNR preflight). Two
runbooks are proposed:

  * RB-REGION-FAILOVER-PROPOSE-001 — fail a critically-degraded region over.
  * RB-TRAFFIC-SHIFT-PROPOSE-001   — shift traffic away from a correlated
    multi-region incident.
"""

from __future__ import annotations

from typing import List

from .models import (
    CorrelatedIncident,
    GlobalHealth,
    Recommendation,
    RunbookProposal,
)

RB_REGION_FAILOVER = "RB-REGION-FAILOVER-PROPOSE-001"
RB_TRAFFIC_SHIFT = "RB-TRAFFIC-SHIFT-PROPOSE-001"


def _phrase(runbook_id: str) -> str:
    return f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"


def propose_failovers(
    global_health: List[GlobalHealth],
    correlation_id: str,
    critical_floor: float,
) -> List[RunbookProposal]:
    proposals: List[RunbookProposal] = []
    for gh in global_health:
        if (
            gh.worst_region is None
            or gh.worst_region_health is None
            or gh.worst_region_health > critical_floor
        ):
            continue
        proposals.append(
            RunbookProposal(
                runbook_id=RB_REGION_FAILOVER,
                target=f"{gh.service}@{gh.worst_region}",
                rationale=(
                    f"Region {gh.worst_region} for service {gh.service} is "
                    f"critically degraded (health="
                    f"{gh.worst_region_health:.3f} <= {critical_floor:.3f})."
                ),
                expected_outcome=(
                    f"Traffic for {gh.service} drains from {gh.worst_region} to "
                    "healthy regions; global weighted health recovers."
                ),
                confirmation_phrase=_phrase(RB_REGION_FAILOVER),
                correlation_id=correlation_id,
            )
        )
    return proposals


def propose_traffic_shifts(
    incidents: List[CorrelatedIncident],
    correlation_id: str,
) -> List[RunbookProposal]:
    proposals: List[RunbookProposal] = []
    for incident in incidents:
        if incident.severity not in {"HIGH", "CRITICAL"}:
            continue
        regions = ", ".join(incident.affected_regions)
        proposals.append(
            RunbookProposal(
                runbook_id=RB_TRAFFIC_SHIFT,
                target=incident.service,
                rationale=(
                    f"Correlated {incident.severity} incident for "
                    f"{incident.service} across {incident.region_count} regions "
                    f"({regions}); mean health {incident.mean_health:.3f}."
                ),
                expected_outcome=(
                    f"Traffic for {incident.service} is rebalanced away from the "
                    "affected regions to restore SLO headroom."
                ),
                confirmation_phrase=_phrase(RB_TRAFFIC_SHIFT),
                correlation_id=correlation_id,
            )
        )
    return proposals


def build_recommendations(
    global_health: List[GlobalHealth],
    incidents: List[CorrelatedIncident],
) -> List[Recommendation]:
    recommendations: List[Recommendation] = []
    for incident in incidents:
        recommendations.append(
            Recommendation(
                service=incident.service,
                recommendation=(
                    f"Investigate correlated degradation of {incident.service} "
                    f"across {incident.region_count} regions and consider a "
                    "gated traffic shift."
                ),
                severity=incident.severity,
                affected_regions=incident.affected_regions,
                confidence=0.8 if incident.severity == "CRITICAL" else 0.6,
            )
        )
    incident_services = {i.service for i in incidents}
    for gh in global_health:
        if gh.status == "healthy" or gh.service in incident_services:
            continue
        recommendations.append(
            Recommendation(
                service=gh.service,
                recommendation=(
                    f"Service {gh.service} is {gh.status}; review degraded "
                    f"regions {gh.degraded_regions or [gh.worst_region]}."
                ),
                severity="HIGH" if gh.status == "critical" else "MEDIUM",
                affected_regions=gh.degraded_regions
                or ([gh.worst_region] if gh.worst_region else []),
                confidence=0.6,
            )
        )
    return recommendations
