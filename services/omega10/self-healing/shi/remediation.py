"""Propose-only self-healing remediation planner.

Maps root-cause findings to APPROVED, gated remediation runbooks. SHI never
executes: each proposal carries the exact confirmation phrase and the target,
and execution runs only through the runbook-executor after a human confirms
(and the PNR preflight passes). Per the tiered-authority policy, TIER2 actions
(rollback, node cordon) have higher blast radius and are never agent-liftable.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from .models import (
    HealthReport,
    RemediationProposal,
    RiskTier,
    RolloutStatus,
    RootCauseCategory,
    RootCauseFinding,
    ServiceHealth,
)

APPROVED_RUNBOOKS = {
    "RB-DEPLOY-RESTART-001": RiskTier.TIER1,
    "RB-DEPLOY-SCALE-001": RiskTier.TIER1,
    "RB-DEPLOY-ROLLBACK-001": RiskTier.TIER2,
    "RB-NODE-CORDON-001": RiskTier.TIER2,
    "RB-EVENTFLOW-REPLAY-001": RiskTier.TIER1,
}


class RemediationPlanner:
    def plan(
        self,
        report_correlation_id: str,
        findings: List[RootCauseFinding],
        service_health: List[ServiceHealth],
    ) -> List[RemediationProposal]:
        health_by_name = {h.name: h for h in service_health}
        proposals: List[RemediationProposal] = []
        seen: set[Tuple[str, str]] = set()

        def add(
            runbook_id: str,
            target: str,
            rationale: str,
            expected: str,
            finding_id: str,
            parameters: Optional[Dict] = None,
        ) -> None:
            key = (runbook_id, target)
            if key in seen:
                return
            seen.add(key)
            proposals.append(
                RemediationProposal(
                    runbookId=runbook_id,
                    target=target,
                    parameters={"target": target, **(parameters or {})},
                    rationale=rationale,
                    expectedOutcome=expected,
                    riskTier=APPROVED_RUNBOOKS[runbook_id],
                    confirmationPhrase=f"CONFIRM RUNBOOK EXECUTION: {runbook_id}",
                    executionTool="runbooks_execute",
                    correlationId=report_correlation_id,
                    addressesFinding=finding_id,
                )
            )

        for f in findings:
            target = f.affected_services[0] if f.affected_services else "platform"

            if f.category == RootCauseCategory.CRASH_LOOP:
                h = health_by_name.get(target)
                # Crash-loop right after a bad rollout -> rollback; else restart.
                if h and h.rollout_status in (
                    RolloutStatus.FAILED,
                    RolloutStatus.STALLED,
                ):
                    add(
                        "RB-DEPLOY-ROLLBACK-001",
                        target,
                        f"{target} is crash-looping on a {h.rollout_status.value} rollout.",
                        "Roll back the deployment to the last healthy revision.",
                        f.finding_id,
                    )
                else:
                    add(
                        "RB-DEPLOY-RESTART-001",
                        target,
                        f"{target} is crash-looping; restart to clear transient state.",
                        "Restart the deployment pods.",
                        f.finding_id,
                    )

            elif f.category == RootCauseCategory.FAILED_ROLLOUT:
                add(
                    "RB-DEPLOY-ROLLBACK-001",
                    target,
                    f"{target} rollout failed/stalled.",
                    "Roll back to the last healthy revision.",
                    f.finding_id,
                )

            elif f.category in (
                RootCauseCategory.RESOURCE_SATURATION,
                RootCauseCategory.LATENCY_REGRESSION,
            ):
                add(
                    "RB-DEPLOY-SCALE-001",
                    target,
                    f"{target} is saturated / latency-regressed; add capacity.",
                    "Scale out the deployment (within HPA max).",
                    f.finding_id,
                    parameters={"direction": "out"},
                )

            elif f.category == RootCauseCategory.DEPENDENCY_CASCADE:
                add(
                    "RB-DEPLOY-RESTART-001",
                    target,
                    f"Restart the unhealthy root dependency '{target}' to relieve the cascade.",
                    "Restart the dependency deployment; re-evaluate dependents after.",
                    f.finding_id,
                )

            elif f.category == RootCauseCategory.NODE_PRESSURE:
                node = ""
                for ev in f.evidence:
                    if ev.startswith("node="):
                        node = ev.split("=", 1)[1]
                add(
                    "RB-NODE-CORDON-001",
                    node or "unknown-node",
                    "Multiple unhealthy services share a node; cordon + drain for reschedule.",
                    "Cordon the node and drain workloads for rescheduling (TIER2).",
                    f.finding_id,
                    parameters={"node": node},
                )

            elif f.category == RootCauseCategory.EVENT_SILENCE:
                topic = f.summary.split("'")[1] if "'" in f.summary else "unknown-topic"
                add(
                    "RB-EVENTFLOW-REPLAY-001",
                    topic,
                    f"Topic '{topic}' is silent; investigate producer + replay if safe.",
                    "Replay from the last checkpoint after producer health is confirmed.",
                    f.finding_id,
                    parameters={"topic": topic},
                )

        # Ordering: TIER1 (safer) first, then TIER2, so operators see the
        # lowest-blast-radius option first.
        proposals.sort(key=lambda p: (p.risk_tier.value,))
        return proposals
