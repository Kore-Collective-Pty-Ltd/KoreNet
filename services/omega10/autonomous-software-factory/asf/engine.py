"""Autonomous Software Factory engine — orchestrates the delivery pipeline.

Given a delivery snapshot, the engine scores pipeline health, detects flaky
tests, scores PR risk, computes DORA metrics, assesses deployment readiness per
environment, and PROPOSES (never executes) pipeline/PR/deploy runbooks. Every
authoritative report is LICK-signed.
"""

from __future__ import annotations

from datetime import datetime
from typing import List, Optional

from .config import Settings
from .dora import compute_dora
from .flaky import detect_flaky
from .models import DeliverySnapshot, FactoryReport, PerformanceBand
from .pipeline import score_pipelines
from .readiness import assess_readiness
from .risk import score_prs
from .runbooks import build_proposals
from .security import LickSigner

_BAND_SCORE = {
    PerformanceBand.ELITE: 1.0,
    PerformanceBand.HIGH: 0.75,
    PerformanceBand.MEDIUM: 0.5,
    PerformanceBand.LOW: 0.25,
}


class FactoryEngine:
    def __init__(self, settings: Settings, signer: LickSigner) -> None:
        self._settings = settings
        self._signer = signer

    def analyze(
        self,
        snapshot: DeliverySnapshot,
        correlation_id: str,
        environments: Optional[List[str]] = None,
    ) -> FactoryReport:
        # 1. Pipeline health.
        pipelines = score_pipelines(snapshot.workflow_runs, self._settings)

        # 2. Flaky tests.
        flaky_tests = detect_flaky(snapshot.test_results, self._settings)

        # 3. PR risk (open PRs only).
        pr_risks = score_prs(snapshot.pull_requests, self._settings)

        # 4. DORA metrics.
        dora = compute_dora(snapshot.deployments, snapshot.window_days)

        # 5. Readiness per environment.
        envs = (
            environments
            or sorted({d.environment for d in snapshot.deployments})
            or ["production"]
        )
        readiness = [
            assess_readiness(
                env, pipelines, flaky_tests, pr_risks, snapshot.deployments
            )
            for env in envs
        ]

        # 6. Propose-only runbooks.
        proposals = build_proposals(
            pipelines, flaky_tests, pr_risks, readiness, correlation_id
        )

        # 7. Overall delivery health = mean of pipeline success, DORA band, and
        #    readiness score.
        pipeline_health = (
            sum(p.success_rate for p in pipelines) / len(pipelines)
            if pipelines
            else 1.0
        )
        dora_score = _BAND_SCORE[dora.overall_band]
        readiness_score = (
            sum(r.score for r in readiness) / len(readiness) if readiness else 1.0
        )
        overall = round((pipeline_health + dora_score + readiness_score) / 3.0, 6)

        report = FactoryReport(
            correlationId=correlation_id,
            generatedAt=datetime.utcnow(),
            overallDeliveryHealth=overall,
            pipelines=pipelines,
            flakyTests=flaky_tests,
            prRisks=pr_risks,
            dora=dora,
            readiness=readiness,
            proposals=proposals,
        )

        # 8. LICK-sign the authoritative payload.
        signable = report.model_dump(
            mode="json", by_alias=True, exclude={"lick_signature"}
        )
        report.lick_signature = self._signer.sign(signable).to_dict()
        return report
