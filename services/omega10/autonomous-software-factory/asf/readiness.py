"""Deployment-readiness assessment.

For a given environment, readiness is gated by concrete, explainable blockers:
  * any FAILING pipeline blocks readiness;
  * any FAILING test (all-fail) blocks readiness;
  * any CRITICAL open-PR risk blocks readiness;
  * a recent failed deployment to the environment blocks readiness.
Score is 1.0 minus a penalty per blocker class. Deterministic.
"""

from __future__ import annotations

from typing import List

from .models import (
    Deployment,
    DeploymentReadiness,
    DeployStatus,
    FlakyClassification,
    FlakyTest,
    PipelineHealth,
    PipelineStatus,
    PrRisk,
    RiskBand,
)


def assess_readiness(
    environment: str,
    pipelines: List[PipelineHealth],
    flaky_tests: List[FlakyTest],
    pr_risks: List[PrRisk],
    deployments: List[Deployment],
) -> DeploymentReadiness:
    blockers: List[str] = []

    failing_pipelines = [
        p.name for p in pipelines if p.status == PipelineStatus.FAILING
    ]
    if failing_pipelines:
        blockers.append(
            f"{len(failing_pipelines)} failing pipeline(s): "
            + ", ".join(sorted(failing_pipelines)[:5])
        )

    failing_tests = [
        t.name for t in flaky_tests if t.classification == FlakyClassification.FAILING
    ]
    if failing_tests:
        blockers.append(
            f"{len(failing_tests)} consistently failing test(s): "
            + ", ".join(sorted(failing_tests)[:5])
        )

    critical_prs = [r.number for r in pr_risks if r.band == RiskBand.CRITICAL]
    if critical_prs:
        blockers.append(
            f"{len(critical_prs)} CRITICAL-risk open PR(s): "
            + ", ".join(str(n) for n in sorted(critical_prs)[:5])
        )

    env_deploys = [d for d in deployments if d.environment == environment]
    recent_failed = [d for d in env_deploys if d.status == DeployStatus.FAILURE]
    if recent_failed:
        blockers.append(
            f"{len(recent_failed)} recent failed deployment(s) to '{environment}'"
        )

    # Penalty per blocker class (max 4 classes).
    score = round(max(0.0, 1.0 - 0.25 * len(blockers)), 6)
    return DeploymentReadiness(
        environment=environment,
        ready=len(blockers) == 0,
        score=score,
        blockers=blockers,
    )
