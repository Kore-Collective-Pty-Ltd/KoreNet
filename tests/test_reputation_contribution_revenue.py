"""Tests for reputation scoring, contribution accounting & revenue sharing.

Covers services/shared/reputation_engine.py (E008) and
services/shared/contribution_revenue.py (E031 / E032).
"""

from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "services", "shared"))

import koreid  # noqa: E402
import reputation_engine as rep  # noqa: E402
import contribution_revenue as cr  # noqa: E402

FIXED = datetime(2026, 7, 4, 12, 0, 0, tzinfo=timezone.utc)


def _kid(n: str) -> str:
    return koreid.mint("AGT", "TRUST", {"e": n}, when=FIXED)


# ---- reputation (E008) ----------------------------------------------------


def test_reputation_positive_events():
    eng = rep.ReputationEngine(clock=lambda: FIXED)
    s = _kid("alice")
    eng.record(s, "payment", 100, at=FIXED)
    eng.record(s, "governance", 50, at=FIXED)
    score = eng.score(s, at=FIXED)
    assert Decimal(score["dimensions"]["payment"]) == Decimal("100.00")
    assert Decimal(score["dimensions"]["governance"]) == Decimal("50.00")
    assert Decimal(score["overall"]) > 0


def test_reputation_decays_over_time():
    eng = rep.ReputationEngine(clock=lambda: FIXED)
    s = _kid("bob")
    eng.record(s, "payment", 100, at=FIXED)
    fresh = Decimal(eng.score(s, at=FIXED)["dimensions"]["payment"])
    # one half-life (90 days) later -> ~50% of the score
    later = FIXED + timedelta(days=90)
    decayed = Decimal(eng.score(s, at=later)["dimensions"]["payment"])
    assert decayed < fresh
    assert abs(decayed - Decimal("50")) < Decimal("1")


def test_fraud_flag_penalises():
    eng = rep.ReputationEngine(clock=lambda: FIXED)
    s = _kid("mallory")
    eng.record(s, "payment", 100, at=FIXED)
    eng.record(s, "payment", 100, fraud_flag=True, at=FIXED)
    # fraud event applies a doubled negative penalty, dragging the score down
    score = Decimal(eng.score(s, at=FIXED)["dimensions"]["payment"])
    assert score < Decimal("100")


def test_reputation_clamped_non_negative():
    eng = rep.ReputationEngine(clock=lambda: FIXED)
    s = _kid("neg")
    eng.record(s, "delivery", -500, at=FIXED)
    assert Decimal(eng.score(s, at=FIXED)["dimensions"]["delivery"]) == Decimal("0.00")


def test_reputation_unknown_dimension():
    eng = rep.ReputationEngine(clock=lambda: FIXED)
    with pytest.raises(rep.ReputationError):
        eng.record(_kid("x"), "unknown", 1, at=FIXED)


def test_reputation_requires_koreid():
    eng = rep.ReputationEngine(clock=lambda: FIXED)
    with pytest.raises(koreid.KoreIdError):
        eng.record("not-a-koreid", "payment", 1, at=FIXED)


def test_reputation_history_and_counts():
    eng = rep.ReputationEngine(clock=lambda: FIXED)
    s = _kid("carol")
    eng.record(s, "payment", 10, at=FIXED)
    eng.record(s, "payment", 20, at=FIXED)
    assert len(eng.history(s)) == 2
    assert eng.score(s, at=FIXED)["event_counts"]["payment"] == 2


# ---- contribution ledger (E031) ------------------------------------------


def test_contribution_recording_and_weights():
    led = cr.ContributionLedger(clock=lambda: FIXED)
    a, b = _kid("a"), _kid("b")
    led.record(a, "pool1", "work", 3, at=FIXED)
    led.record(a, "pool1", "capital", 1, at=FIXED)
    led.record(b, "pool1", "work", 2, at=FIXED)
    weights = led.weights_for_pool("pool1")
    assert weights[a] == Decimal("4")
    assert weights[b] == Decimal("2")
    assert led.total_weight("pool1") == Decimal("6")


def test_contribution_positive_weight_enforced():
    led = cr.ContributionLedger(clock=lambda: FIXED)
    with pytest.raises(cr.ContributionError):
        led.record(_kid("a"), "pool1", "work", 0, at=FIXED)


def test_contribution_requires_koreid():
    led = cr.ContributionLedger(clock=lambda: FIXED)
    with pytest.raises(koreid.KoreIdError):
        led.record("not-a-koreid", "pool1", "work", 1, at=FIXED)


# ---- revenue distribution (E032) -----------------------------------------


def test_revenue_split_pro_rata_exact():
    led = cr.ContributionLedger(clock=lambda: FIXED)
    a, b, c = _kid("a"), _kid("b"), _kid("c")
    led.record(a, "q3", "work", 3, at=FIXED)
    led.record(b, "q3", "work", 1, at=FIXED)
    led.record(c, "q3", "work", 1, at=FIXED)
    dist = cr.RevenueDistributor(led, clock=lambda: FIXED).distribute(
        "q3", "1000.00", "LIFE", at=FIXED
    )
    # 3:1:1 of 1000 -> 600 / 200 / 200
    assert dist.shares[a] == Decimal("600.00")
    assert dist.shares[b] == Decimal("200.00")
    assert dist.shares[c] == Decimal("200.00")
    # exact-sum invariant
    assert sum(dist.shares.values(), Decimal(0)) == Decimal("1000.00")


def test_revenue_split_remainder_to_largest():
    led = cr.ContributionLedger(clock=lambda: FIXED)
    a, b, c = _kid("a"), _kid("b"), _kid("c")
    led.record(a, "p", "work", 1, at=FIXED)
    led.record(b, "p", "work", 1, at=FIXED)
    led.record(c, "p", "work", 1, at=FIXED)
    # 100 / 3 = 33.33 each floor -> 99.99, remainder 0.01 to a deterministic top
    dist = cr.RevenueDistributor(led, clock=lambda: FIXED).distribute(
        "p", "100.00", "LIFE", at=FIXED
    )
    total = sum(dist.shares.values(), Decimal(0))
    assert total == Decimal("100.00")
    # each gets at least the floor share
    for v in dist.shares.values():
        assert v >= Decimal("33.33")


def test_revenue_no_contributions_fails():
    led = cr.ContributionLedger(clock=lambda: FIXED)
    with pytest.raises(cr.RevenueShareError, match="no contributions"):
        cr.RevenueDistributor(led, clock=lambda: FIXED).distribute(
            "empty", "10.00", "LIFE", at=FIXED
        )


def test_revenue_positive_total_enforced():
    led = cr.ContributionLedger(clock=lambda: FIXED)
    led.record(_kid("a"), "p", "work", 1, at=FIXED)
    dist = cr.RevenueDistributor(led, clock=lambda: FIXED)
    with pytest.raises(cr.RevenueShareError):
        dist.distribute("p", "0", "LIFE", at=FIXED)


def test_revenue_unit_validation():
    led = cr.ContributionLedger(clock=lambda: FIXED)
    led.record(_kid("a"), "p", "work", 1, at=FIXED)
    dist = cr.RevenueDistributor(led, clock=lambda: FIXED)
    with pytest.raises(cr.RevenueShareError):
        dist.distribute("p", "10.00", "life", at=FIXED)  # not UPPER


def test_revenue_distribution_kore_id_and_events():
    led = cr.ContributionLedger(clock=lambda: FIXED)
    led.record(_kid("a"), "p", "work", 1, at=FIXED)
    events = []
    dist = cr.RevenueDistributor(
        led, clock=lambda: FIXED, event_sink=lambda s, b: events.append(s)
    ).distribute("p", "10.00", "LIFE", at=FIXED)
    assert dist.id.startswith("KID-RVSHR-LEDGER-")
    assert "revenue.distributed" in events
