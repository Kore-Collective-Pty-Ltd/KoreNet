"""PROPOSE-ONLY runbook builders.

ASF never merges, deploys, or triggers a build. It PROPOSES gated runbooks:
  * RB-PIPELINE-RETRY-001    — a failing pipeline whose failures look flaky.
  * RB-PR-BLOCK-001          — a CRITICAL-risk open PR; propose a merge hold.
  * RB-DEPLOY-PROMOTE-001    — an environment is ready; propose promotion.
  * RB-ROLLBACK-RECOMMEND-001 — a failed deployment; propose rollback.
Each proposal carries the exact confirmation phrase a human must supply to the
runbook executor (which additionally enforces the PNR preflight gate).
"""

from __future__ import annotations

from typing import List, Optional

from .models import (
    DeploymentReadiness,
    FlakyClassification,
    FlakyTest,
    PipelineHealth,
    PipelineStatus,
    PrRisk,
    RiskBand,
    RunbookProposal,
)

RB_PIPELINE_RETRY = "RB-PIPELINE-RETRY-001"
RB_PR_BLOCK = "RB-PR-BLOCK-001"
RB_DEPLOY_PROMOTE = "RB-DEPLOY-PROMOTE-001"
RB_ROLLBACK_RECOMMEND = "RB-ROLLBACK-RECOMMEND-001"


def _phrase(runbook_id: str) -> str:
    return f"CONFIRM RUNBOOK EXECUTION: {runbook_id}"


def propose_pipeline_retry(
    pipeline: PipelineHealth, flaky_tests: List[FlakyTest], correlation_id: str
) -> Optional[RunbookProposal]:
    if pipeline.status != PipelineStatus.FAILING:
        return None
    flaky = [
        t.name for t in flaky_tests if t.classification == FlakyClassification.FLAKY
    ]
    if not flaky:
        return None
    return RunbookProposal(
        runbookId=RB_PIPELINE_RETRY,
        target=pipeline.name,
        rationale=(
            f"Pipeline '{pipeline.name}' is FAILING (success rate "
            f"{pipeline.success_rate:.2f}) with {len(flaky)} flaky test(s) "
            f"implicated; a retry may clear a non-deterministic failure."
        ),
        expectedOutcome="A re-run of the pipeline is proposed; no code changes.",
        confirmationPhrase=_phrase(RB_PIPELINE_RETRY),
        correlationId=correlation_id,
    )


def propose_pr_block(risk: PrRisk, correlation_id: str) -> Optional[RunbookProposal]:
    if risk.band != RiskBand.CRITICAL:
        return None
    return RunbookProposal(
        runbookId=RB_PR_BLOCK,
        target=f"PR#{risk.number}",
        rationale=(
            f"PR #{risk.number} scored CRITICAL risk ({risk.risk_score:.2f}); "
            f"{risk.recommendation}"
        ),
        expectedOutcome=(
            f"A merge hold on PR #{risk.number} is proposed pending human review."
        ),
        confirmationPhrase=_phrase(RB_PR_BLOCK),
        correlationId=correlation_id,
    )


def propose_deploy_promote(
    readiness: DeploymentReadiness, correlation_id: str
) -> Optional[RunbookProposal]:
    if not readiness.ready:
        return None
    return RunbookProposal(
        runbookId=RB_DEPLOY_PROMOTE,
        target=readiness.environment,
        rationale=(
            f"Environment '{readiness.environment}' is ready (score "
            f"{readiness.score:.2f}, no blockers)."
        ),
        expectedOutcome=(
            f"Promotion to '{readiness.environment}' is proposed pending human "
            f"confirmation."
        ),
        confirmationPhrase=_phrase(RB_DEPLOY_PROMOTE),
        correlationId=correlation_id,
    )


def propose_rollback(
    readiness: DeploymentReadiness, correlation_id: str
) -> Optional[RunbookProposal]:
    failed_blockers = [b for b in readiness.blockers if "failed deployment" in b]
    if not failed_blockers:
        return None
    return RunbookProposal(
        runbookId=RB_ROLLBACK_RECOMMEND,
        target=readiness.environment,
        rationale=(
            f"Environment '{readiness.environment}' has a recent failed "
            f"deployment: {failed_blockers[0]}"
        ),
        expectedOutcome=(
            f"A rollback of '{readiness.environment}' to the last known-good "
            f"release is proposed pending human confirmation."
        ),
        confirmationPhrase=_phrase(RB_ROLLBACK_RECOMMEND),
        correlationId=correlation_id,
    )


def build_proposals(
    pipelines: List[PipelineHealth],
    flaky_tests: List[FlakyTest],
    pr_risks: List[PrRisk],
    readiness: List[DeploymentReadiness],
    correlation_id: str,
) -> List[RunbookProposal]:
    proposals: List[RunbookProposal] = []
    for pipeline in pipelines:
        p = propose_pipeline_retry(pipeline, flaky_tests, correlation_id)
        if p is not None:
            proposals.append(p)
    for risk in pr_risks:
        p = propose_pr_block(risk, correlation_id)
        if p is not None:
            proposals.append(p)
    for r in readiness:
        promote = propose_deploy_promote(r, correlation_id)
        if promote is not None:
            proposals.append(promote)
        rollback = propose_rollback(r, correlation_id)
        if rollback is not None:
            proposals.append(rollback)
    return proposals
