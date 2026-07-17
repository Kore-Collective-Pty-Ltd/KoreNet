"""Tests for PR risk scoring and DORA metrics."""

from __future__ import annotations

from asf.dora import compute_dora
from asf.models import (
    Deployment,
    DeployStatus,
    PerformanceBand,
    PullRequest,
    RiskBand,
)
from asf.risk import score_pr, score_prs


def test_low_risk_pr(settings, pull_requests):
    risks = score_prs(pull_requests, settings)
    by_num = {r.number: r for r in risks}
    assert by_num[1].band == RiskBand.LOW
    assert by_num[1].risk_score < 0.4


def test_critical_risk_pr(settings, pull_requests):
    risks = score_prs(pull_requests, settings)
    by_num = {r.number: r for r in risks}
    # PR 2: huge, no review, failing tests -> CRITICAL
    assert by_num[2].band == RiskBand.CRITICAL
    assert by_num[2].factors["testRisk"] == 1.0
    assert by_num[2].factors["reviewRisk"] == 1.0


def test_pr_risk_factors_recorded(settings):
    pr = PullRequest(
        number=9,
        additions=400,
        deletions=400,
        changedFiles=10,
        reviewCount=1,
        approved=True,
        testsPassed=True,
    )
    risk = score_pr(pr, settings)
    assert set(risk.factors.keys()) == {
        "sizeRisk",
        "testRisk",
        "reviewRisk",
        "spreadRisk",
    }
    assert 0.0 <= risk.risk_score <= 1.0


def test_merged_prs_excluded(settings):
    from datetime import datetime

    pr = PullRequest(number=5, additions=1, deletions=1, mergedAt=datetime.utcnow())
    assert score_prs([pr], settings) == []


def test_dora_elite(settings):
    # 10 deploys/day, sub-hour lead, 0 failures -> ELITE.
    deploys = [
        Deployment(id=str(i), status=DeployStatus.SUCCESS, leadTimeSeconds=600)
        for i in range(10)
    ]
    dora = compute_dora(deploys, window_days=1.0)
    assert dora.deployment_frequency_band == PerformanceBand.ELITE
    assert dora.lead_time_band == PerformanceBand.ELITE
    assert dora.change_failure_band == PerformanceBand.ELITE
    assert dora.overall_band == PerformanceBand.ELITE


def test_dora_change_failure_rate(settings, deployments):
    dora = compute_dora(deployments, window_days=7.0)
    # 1 failure of 3 -> ~0.333 -> MEDIUM band.
    assert abs(dora.change_failure_rate - (1 / 3)) < 1e-6
    assert dora.change_failure_band == PerformanceBand.MEDIUM


def test_dora_overall_is_worst(settings):
    # Elite frequency but low lead time -> overall bounded by worst.
    deploys = [
        Deployment(id=str(i), status=DeployStatus.SUCCESS, leadTimeSeconds=1_000_000)
        for i in range(10)
    ]
    dora = compute_dora(deploys, window_days=1.0)
    assert dora.deployment_frequency_band == PerformanceBand.ELITE
    assert dora.lead_time_band == PerformanceBand.LOW
    assert dora.overall_band == PerformanceBand.LOW


def test_dora_empty(settings):
    dora = compute_dora([], window_days=7.0)
    assert dora.change_failure_rate == 0.0
    assert dora.deployment_frequency_per_day == 0.0
