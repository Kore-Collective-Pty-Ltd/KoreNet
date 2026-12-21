"""Tests for the engine pipeline, readiness, propose-only runbooks, and signing."""

from __future__ import annotations

from asf.engine import FactoryEngine
from asf.models import (
    DeliverySnapshot,
    Deployment,
    DeployStatus,
    PipelineHealth,
    PipelineStatus,
    PrRisk,
    RiskBand,
)
from asf.readiness import assess_readiness
from asf.runbooks import (
    RB_DEPLOY_PROMOTE,
    RB_PR_BLOCK,
    RB_ROLLBACK_RECOMMEND,
    build_proposals,
    propose_deploy_promote,
    propose_pr_block,
    propose_rollback,
)


def _snapshot(workflow_runs, test_results, pull_requests, deployments):
    return DeliverySnapshot(
        workflowRuns=workflow_runs,
        pullRequests=pull_requests,
        testResults=test_results,
        deployments=deployments,
        windowDays=7.0,
    )


def test_engine_signed_report(
    settings, signer, workflow_runs, test_results, pull_requests, deployments
):
    engine = FactoryEngine(settings, signer)
    snap = _snapshot(workflow_runs, test_results, pull_requests, deployments)
    report = engine.analyze(snap, "cid-1")
    assert report.correlation_id == "cid-1"
    assert report.pipelines
    assert report.flaky_tests
    assert report.pr_risks
    assert report.dora is not None
    assert report.readiness
    assert report.lick_signature["algorithm"] == "HMAC-SHA256"
    assert 0.0 <= report.overall_delivery_health <= 1.0


def test_signature_verifies(
    settings, signer, workflow_runs, test_results, pull_requests, deployments
):
    from asf.security import LickSignature

    engine = FactoryEngine(settings, signer)
    snap = _snapshot(workflow_runs, test_results, pull_requests, deployments)
    report = engine.analyze(snap, "cid-2")
    signable = report.model_dump(mode="json", by_alias=True, exclude={"lick_signature"})
    sig = report.lick_signature
    assert signer.verify(
        signable,
        LickSignature(
            signature=sig["signature"],
            timestamp=sig["timestamp"],
            nonce=sig["nonce"],
            key_id=sig["keyId"],
        ),
    )


def test_readiness_blocked_by_failing_pipeline():
    pipelines = [
        PipelineHealth(
            name="ci",
            totalRuns=3,
            successRate=0.3,
            failureRate=0.7,
            meanDurationSeconds=100,
            status=PipelineStatus.FAILING,
        )
    ]
    readiness = assess_readiness("production", pipelines, [], [], [])
    assert readiness.ready is False
    assert any("failing pipeline" in b for b in readiness.blockers)


def test_readiness_ready_when_clean():
    pipelines = [
        PipelineHealth(
            name="ci",
            totalRuns=3,
            successRate=1.0,
            failureRate=0.0,
            meanDurationSeconds=100,
            status=PipelineStatus.HEALTHY,
        )
    ]
    readiness = assess_readiness("production", pipelines, [], [], [])
    assert readiness.ready is True
    assert readiness.blockers == []
    assert readiness.score == 1.0


def test_promote_proposed_when_ready():
    readiness = assess_readiness("production", [], [], [], [])
    rb = propose_deploy_promote(readiness, "cid")
    assert rb is not None
    assert rb.runbook_id == RB_DEPLOY_PROMOTE
    assert rb.confirmation_phrase == f"CONFIRM RUNBOOK EXECUTION: {RB_DEPLOY_PROMOTE}"


def test_rollback_proposed_on_failed_deploy():
    deploys = [
        Deployment(id="d", environment="production", status=DeployStatus.FAILURE)
    ]
    readiness = assess_readiness("production", [], [], [], deploys)
    rb = propose_rollback(readiness, "cid")
    assert rb is not None
    assert rb.runbook_id == RB_ROLLBACK_RECOMMEND


def test_pr_block_proposed_for_critical():
    risk = PrRisk(
        number=7,
        riskScore=0.9,
        band=RiskBand.CRITICAL,
        factors={},
        recommendation="block",
    )
    rb = propose_pr_block(risk, "cid")
    assert rb is not None
    assert rb.runbook_id == RB_PR_BLOCK
    assert rb.target == "PR#7"


def test_build_proposals_combines(
    settings, workflow_runs, test_results, pull_requests, deployments
):
    from asf.dora import compute_dora  # noqa: F401
    from asf.flaky import detect_flaky
    from asf.pipeline import score_pipelines
    from asf.risk import score_prs

    pipelines = score_pipelines(workflow_runs, settings)
    flaky = detect_flaky(test_results, settings)
    risks = score_prs(pull_requests, settings)
    readiness = [assess_readiness("production", pipelines, flaky, risks, deployments)]
    proposals = build_proposals(pipelines, flaky, risks, readiness, "cid")
    ids = {p.runbook_id for p in proposals}
    # PR 2 is CRITICAL -> block proposal present.
    assert RB_PR_BLOCK in ids
