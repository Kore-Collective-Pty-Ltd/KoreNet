"""Deterministic engine + security tests for Churn & Retention Intelligence."""

from __future__ import annotations

import asyncio
from decimal import Decimal

import pytest
from churn.churn import cohort_drift as compute_cohort_drift
from churn.churn import (
    decline_ratio,
    retention_rate,
    score_customer,
    score_customers,
)
from churn.config import Settings
from churn.models import ChurnSnapshot, ChurnStatus
from churn.runbooks import (
    RB_CHURN_COHORT_REVIEW,
    RB_CHURN_ESCALATE_VIP,
    RB_CHURN_REENGAGE_DORMANT,
    RB_CHURN_SAVE_OFFER,
)
from churn.security import JwtVerifier, LickSigner, SecurityError
from churn.upstream import UpstreamClient, UpstreamError


def test_customer_statuses(
    settings, cust_healthy, cust_dormant_vip, cust_highrisk, cust_declining, cust_warn
):
    assert score_customer(cust_healthy, settings).status == ChurnStatus.HEALTHY
    assert score_customer(cust_dormant_vip, settings).status == ChurnStatus.FAILING
    assert score_customer(cust_highrisk, settings).status == ChurnStatus.FAILING
    assert score_customer(cust_declining, settings).status == ChurnStatus.DEGRADED
    assert score_customer(cust_warn, settings).status == ChurnStatus.DEGRADED


def test_retention_rate_exact():
    assert retention_rate(90, 100) == Decimal("0.9000")
    assert retention_rate(1, 3) == Decimal("0.3333")
    assert retention_rate(5, 0) == Decimal("0")
    assert retention_rate(1000, 1000) == Decimal("1.0000")


def test_decline_ratio_exact():
    assert decline_ratio(Decimal(10), Decimal(8)) == Decimal("0.2000")
    assert decline_ratio(Decimal(10), Decimal(10)) == Decimal("0")
    assert decline_ratio(Decimal(10), Decimal(12)) == Decimal("0")
    assert decline_ratio(Decimal(0), Decimal(5)) == Decimal("0")


def test_dormancy_breach_and_headroom(settings, cust_dormant_vip, cust_healthy):
    breached = score_customer(cust_dormant_vip, settings)
    assert breached.dormancy_breach is True
    assert breached.dormancy_headroom_days == -15
    ok = score_customer(cust_healthy, settings)
    assert ok.dormancy_breach is False
    assert ok.dormancy_headroom_days == 45


def test_frequency_and_monetary_flags(settings, cust_highrisk, cust_declining):
    high = score_customer(cust_highrisk, settings)
    assert high.frequency_breach is True
    assert high.monetary_breach is True
    assert high.engagement_low is True
    declining = score_customer(cust_declining, settings)
    assert declining.frequency_breach is True
    assert declining.monetary_breach is False


def test_warn_recency_degraded(settings, cust_warn):
    scored = score_customer(cust_warn, settings)
    assert scored.status == ChurnStatus.DEGRADED
    assert scored.recency_ratio == Decimal("0.89")
    assert scored.dormancy_breach is False


def test_score_bounds(
    settings, cust_healthy, cust_dormant_vip, cust_highrisk, cust_declining, cust_warn
):
    for c in (
        cust_healthy,
        cust_dormant_vip,
        cust_highrisk,
        cust_declining,
        cust_warn,
    ):
        scored = score_customer(c, settings)
        assert Decimal("0") <= scored.score <= Decimal("1")
    healthy = score_customer(cust_healthy, settings)
    assert healthy.score == Decimal("1.00")


def test_engine_signed_report_counts(engine, snapshot):
    report = engine.analyze(snapshot, "corr-1")
    assert report.customer_count == 5
    assert report.all_healthy is False
    assert report.failing_count == 2
    assert report.degraded_count == 2
    assert report.breach_count == 4
    assert report.lick_signature is not None
    assert report.lick_signature["algorithm"] == "HMAC-SHA256"


def test_engine_proposals_all_ids(engine, snapshot):
    report = engine.analyze(snapshot, "corr-2")
    ids = {p.runbook_id for p in report.proposals}
    assert RB_CHURN_SAVE_OFFER in ids
    assert RB_CHURN_REENGAGE_DORMANT in ids
    assert RB_CHURN_COHORT_REVIEW in ids
    assert RB_CHURN_ESCALATE_VIP in ids
    for p in report.proposals:
        assert p.confirmation_phrase == f"CONFIRM RUNBOOK EXECUTION: {p.runbook_id}"
        assert p.execution_tool == "runbooks_execute"


def test_dormancy_projection(engine, snapshot):
    views = engine.dormancy(snapshot)
    assert len(views) == 5
    dormant = [v for v in views if v.dormant]
    assert any(v.customer_id == "cust-dormant-vip" for v in dormant)


def test_cohort_drift(engine, snapshot):
    drifts = engine.cohorts(snapshot)
    assert len(drifts) == 2
    by_id = {d.cohort_id: d for d in drifts}
    drifted = by_id["coh-drift"]
    assert drifted.drift_breach is True
    assert drifted.review_advised is True
    assert drifted.status == ChurnStatus.FAILING
    stable = by_id["coh-stable"]
    assert stable.review_advised is False
    assert stable.status == ChurnStatus.HEALTHY


def test_ordering_failing_first(settings, snapshot):
    scored = score_customers(snapshot.customers, settings)
    assert scored[0].status == ChurnStatus.FAILING
    assert scored[0].customer_id == "cust-highrisk"
    assert scored[-1].status == ChurnStatus.HEALTHY


def test_lick_sign_and_verify(signer):
    payload = {"a": 1, "b": "two"}
    sig = signer.sign(payload)
    assert sig.algorithm == "HMAC-SHA256"
    assert signer.verify(payload, sig.to_dict()) is True
    assert signer.verify({"a": 2}, sig.to_dict()) is False


def test_lick_disabled_refuses():
    settings = Settings(lick_key=None, lick_allow_dev_key=False)
    signer = LickSigner(settings)
    assert signer.enabled is False
    with pytest.raises(SecurityError) as exc:
        signer.sign({"x": 1})
    assert exc.value.code == "LICK_KEY_NOT_PROVISIONED"
    assert exc.value.http_status == 503


def test_jwt_enforced_missing_token():
    settings = Settings(auth_enforce=True, jwt_public_key="dummy")
    verifier = JwtVerifier(settings)
    with pytest.raises(SecurityError) as exc:
        verifier.verify(None)
    assert exc.value.code == "JWT_MISSING"
    assert exc.value.http_status == 401


def test_jwt_not_enforced_anonymous():
    settings = Settings(auth_enforce=False)
    verifier = JwtVerifier(settings)
    claims = verifier.verify(None)
    assert claims["sub"] == "anonymous"
    assert claims["enforced"] is False


def test_upstream_not_configured_fail_closed():
    settings = Settings(metrics_api_base_url=None)
    client = UpstreamClient(settings)
    assert client.configured is False
    with pytest.raises(UpstreamError) as exc:
        asyncio.run(client.snapshot())
    assert exc.value.code == "UPSTREAM_NOT_CONFIGURED"
    assert exc.value.http_status == 503


def test_parse_snapshot_roundtrip():
    payload = {
        "customers": [
            {
                "customerId": "cust-x1",
                "segment": "RETAIL",
                "tenureDays": 200,
                "monetaryValue": "1500.50",
                "daysSinceLastActivity": 5,
                "priorFrequency": 10,
                "recentFrequency": 9,
                "priorMonetary": "1000",
                "recentMonetary": "950",
                "engagementScore": "0.95",
            }
        ],
        "cohorts": [
            {
                "cohortId": "coh-x1",
                "label": "2026-Q1",
                "priorRetained": 80,
                "priorTotal": 100,
                "recentRetained": 78,
                "recentTotal": 100,
            }
        ],
    }
    snap = UpstreamClient.parse_snapshot(payload)
    assert isinstance(snap, ChurnSnapshot)
    assert len(snap.customers) == 1
    assert len(snap.cohorts) == 1
    assert snap.customers[0].customer_id == "cust-x1"
    assert snap.customers[0].monetary_value == Decimal("1500.50")
    assert snap.cohorts[0].cohort_id == "coh-x1"


def test_cohort_drift_values(settings, cohort_stable, cohort_drift):
    drifts = compute_cohort_drift([cohort_stable, cohort_drift], settings)
    by_id = {d.cohort_id: d for d in drifts}
    stable = by_id["coh-stable"]
    assert stable.prior_retention == Decimal("0.9000")
    assert stable.recent_retention == Decimal("0.8800")
    assert stable.retention_drift == Decimal("0.0200")
    drifted = by_id["coh-drift"]
    assert drifted.retention_drift == Decimal("0.3000")
