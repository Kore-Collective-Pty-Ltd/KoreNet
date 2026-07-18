"""Tests for the SLO engine, error budgets, burn rates, forecasts, runbooks,
LICK signing, JWT enforcement, and the upstream fail-closed path.
"""

from __future__ import annotations

import asyncio
from decimal import Decimal

import pytest
from slo.burnrate import compute_burn_rates, forecast_budgets
from slo.config import Settings
from slo.engine import SloEngine
from slo.errorbudget import compute_error_budgets
from slo.models import Severity, SloSnapshot
from slo.runbooks import RB_BUDGET_REVIEW, RB_BURN_ALERT, RB_FREEZE
from slo.security import JwtVerifier, LickSignature, LickSigner, SecurityError
from slo.upstream import UpstreamClient, UpstreamError


def _snap(slos):
    return SloSnapshot(slos=slos)


def test_error_budget_exhaustion_and_compliance(settings, slos):
    budgets = {b.slo_name: b for b in compute_error_budgets(slos, settings)}
    checkout = budgets["checkout-availability"]
    assert checkout.allowed_bad == Decimal("1000.00")  # 1M * 0.001 rounded to 1e-6
    assert checkout.budget_consumed_fraction == Decimal("5")  # 5000/1000
    assert checkout.exhausted is True
    assert checkout.compliant is False

    search = budgets["search-availability"]
    assert search.compliant is True
    assert search.exhausted is False
    assert search.budget_consumed_fraction == Decimal("0.5")


def test_burn_rate_severity(settings, slos):
    rates = compute_burn_rates(slos, settings)
    by_key = {(b.slo_name, b.window): b for b in rates}
    fast = by_key[("checkout-availability", "1h")]
    assert fast.burn_rate == Decimal("20")
    assert fast.severity == Severity.CRITICAL
    assert fast.threshold_exceeded is True

    slow = by_key[("checkout-availability", "6h")]
    assert slow.burn_rate == Decimal("10")
    assert slow.severity == Severity.HIGH

    healthy = by_key[("search-availability", "1h")]
    assert healthy.severity == Severity.LOW
    assert healthy.threshold_exceeded is False


def test_min_window_events_filter(settings, slos):
    strict = Settings(lick_allow_dev_key=True, min_window_events=1_000_000)
    assert compute_burn_rates(slos, strict) == []


def test_forecast_exhaustion(settings, slos):
    forecasts = {f.slo_name: f for f in forecast_budgets(slos, settings)}
    checkout = forecasts["checkout-availability"]
    assert checkout.exhaustion_within_window is True
    api = forecasts["api-latency"]
    # 85% consumed at 700/720h -> projected < 1, does NOT exhaust in-window.
    assert api.exhaustion_within_window is False
    assert api.projected_end_consumption < Decimal("1")


def test_engine_signed_report_and_proposals(signer, settings, slos):
    engine = SloEngine(settings, signer)
    report = engine.analyze(_snap(slos), "cid-1")
    assert report.correlation_id == "cid-1"
    assert report.slo_count == 3
    assert report.overall_compliant is False
    assert report.lick_signature["algorithm"] == "HMAC-SHA256"

    ids = {p.runbook_id for p in report.proposals}
    assert RB_FREEZE in ids  # checkout exhausted / fast burn
    assert RB_BUDGET_REVIEW in ids  # api-latency low remaining
    for p in report.proposals:
        assert p.confirmation_phrase == f"CONFIRM RUNBOOK EXECUTION: {p.runbook_id}"

    # A frozen SLO is not also alerted/reviewed (dedup by slo name).
    freeze_targets = [p.target for p in report.proposals if p.runbook_id == RB_FREEZE]
    assert "checkout-availability" in freeze_targets
    review_targets = [
        p.target for p in report.proposals if p.runbook_id == RB_BUDGET_REVIEW
    ]
    assert "checkout-availability" not in review_targets


def test_burn_alert_without_freeze():
    # A sustained moderate burn (7x allowed -> HIGH, below freeze 14.4) that is
    # NOT forecast to exhaust the compliance window -> burn alert, no freeze.
    from slo.models import BurnObservation, SloSpec

    spec = SloSpec(
        sloName="svc",
        objective=Decimal("0.99"),  # allowed error rate 1%
        windowDays=30,
        totalEvents=1_000_000,
        badEvents=1_000,  # 0.1% -> consumed 0.1, compliant, not exhausted
        elapsedHours=360.0,  # halfway -> projected consumption 0.2, no exhaust
        burnWindows=[
            BurnObservation(
                window="1h", hours=1.0, totalEvents=10_000, badEvents=700
            )  # 7% observed -> 7x allowed -> HIGH burn
        ],
    )
    settings = Settings(lick_allow_dev_key=True)
    signer = LickSigner(settings)
    report = SloEngine(settings, signer).analyze(SloSnapshot(slos=[spec]), "cid-b")
    ids = {p.runbook_id for p in report.proposals}
    assert RB_BURN_ALERT in ids
    assert RB_FREEZE not in ids


def test_zero_tolerance_objective():
    from slo.models import SloSpec

    spec = SloSpec(
        sloName="zero",
        objective=Decimal("1"),
        windowDays=30,
        totalEvents=1000,
        badEvents=1,
        elapsedHours=1.0,
    )
    eb = compute_error_budgets([spec], Settings(lick_allow_dev_key=True))[0]
    assert eb.allowed_bad == Decimal("0.00")
    assert eb.exhausted is True
    assert eb.compliant is False


def test_lick_disabled_without_key():
    s = LickSigner(Settings(lick_allow_dev_key=False))
    assert s.enabled is False
    with pytest.raises(SecurityError) as exc:
        s.sign({"a": 1})
    assert exc.value.code == "LICK_KEY_NOT_PROVISIONED"


def test_signature_verifies(signer, settings, slos):
    report = SloEngine(settings, signer).analyze(_snap(slos), "cid-3")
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


def test_jwt_enforced_requires_token():
    with pytest.raises(SecurityError) as exc:
        JwtVerifier(Settings(auth_enforce=True)).verify(None)
    assert exc.value.code == "JWT_MISSING"


def test_upstream_fail_closed():
    client = UpstreamClient(Settings(sli_api_base_url=None))
    assert client.configured is False
    with pytest.raises(UpstreamError) as exc:
        asyncio.run(client.snapshot("cid"))
    assert exc.value.code == "UPSTREAM_NOT_CONFIGURED"


def test_upstream_parse_snapshot():
    body = {
        "slos": [
            {
                "sloName": "s1",
                "objective": "0.999",
                "windowDays": 30,
                "totalEvents": 1000,
                "badEvents": 2,
                "elapsedHours": 10,
                "burnWindows": [
                    {"window": "1h", "hours": 1, "totalEvents": 100, "badEvents": 1}
                ],
            }
        ]
    }
    snap = UpstreamClient.parse_snapshot(body)
    assert len(snap.slos) == 1
    assert snap.slos[0].objective == Decimal("0.999")
    assert snap.slos[0].burn_windows[0].total_events == 100
