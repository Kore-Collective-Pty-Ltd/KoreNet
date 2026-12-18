"""Tests for shadow-mode platform extensions q1–q12.

Each capability is pure, deterministic, fail-closed, and moves no money. Covers
the happy path + a fail-closed path for every q1–q12 extension.
"""

from __future__ import annotations

import os
import sys
from datetime import datetime, timezone
from decimal import Decimal

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "services", "shared"))

import shadow_extensions as sx  # noqa: E402
from shadow_extensions import ShadowExtensionError  # noqa: E402


# ------------------------------------------------------------------- q1
def test_q1_settlement_batch_aggregate():
    agg = sx.SettlementBatchAggregator()
    out = agg.aggregate(
        [
            {
                "corridor": "ZA-US",
                "currency": "USD",
                "amount": "100.00",
                "state": "SETTLED",
            },
            {
                "corridor": "ZA-US",
                "currency": "USD",
                "amount": "50.00",
                "state": "CLEARED",
            },
            {
                "corridor": "ZA-ZA",
                "currency": "ZAR",
                "amount": "200.00",
                "state": "SETTLED",
            },
        ]
    )
    assert out["grand_total"] == "350.00"
    assert out["by_currency"]["USD"] == "150.00"
    assert out["by_corridor"]["ZA-US"] == "150.00"
    assert out["by_state"]["SETTLED"]["count"] == 2
    assert out["anchor"].startswith("KID-SBATCH-SHADOW-")


def test_q1_empty_fails_closed():
    with pytest.raises(ShadowExtensionError):
        sx.SettlementBatchAggregator().aggregate([])


# ------------------------------------------------------------------- q2
def test_q2_release_projector_within_budget():
    proj = sx.SettlementReleaseProjector()
    out = proj.project(
        [
            {"id": "S1", "priority": 10, "amount": "300"},
            {"id": "S2", "priority": 40, "amount": "500"},
            {"id": "S3", "priority": 20, "amount": "400"},
        ],
        budget="900",
        currency="USD",
    )
    # priority order: S2(40)->S3(20)->S1(10); budget 900 covers S2(500)+S3(400)=900, S1 held
    assert out["released_count"] == 2
    assert out["residual_budget"] == "0"
    assert out["lines"][0]["settlement_id"] == "S2"
    held = [l for l in out["lines"] if not l["released"]]
    assert held[0]["settlement_id"] == "S1"


def test_q2_bad_amount_fails_closed():
    with pytest.raises(ShadowExtensionError):
        sx.SettlementReleaseProjector().project(
            [{"id": "S1", "priority": 10, "amount": "-1"}], budget="10", currency="USD"
        )


# ------------------------------------------------------------------- q3
def test_q3_statement_recon_matches_and_breaks():
    v = sx.StatementReconView()
    out = v.reconcile(
        entries=[
            {"uetr": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa", "amount": "100"},
            {"uetr": "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb", "amount": "55"},
            {"uetr": "cccccccc-cccc-4ccc-8ccc-cccccccccccc", "amount": "10"},
        ],
        expected=[
            {"uetr": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa", "amount": "100"},
            {"uetr": "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb", "amount": "50"},
            {"uetr": "dddddddd-dddd-4ddd-8ddd-dddddddddddd", "amount": "5"},
        ],
    )
    assert out["balanced"] is False
    assert "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa" in out["matched"]
    assert out["amount_mismatch"][0]["uetr"].startswith("bbbb")
    assert "dddddddd-dddd-4ddd-8ddd-dddddddddddd" in out["missing_from_statement"]
    assert "cccccccc-cccc-4ccc-8ccc-cccccccccccc" in out["unexpected_on_statement"]


def test_q3_duplicate_uetr_fails_closed():
    with pytest.raises(ShadowExtensionError):
        sx.StatementReconView().reconcile(
            entries=[{"uetr": "x", "amount": "1"}, {"uetr": "x", "amount": "2"}],
            expected=[],
        )


# ------------------------------------------------------------------- q4
def test_q4_return_classifier_outcomes():
    c = sx.ReturnMessageClassifier()
    assert (
        c.classify({"message_type": "pacs.002", "status": "ACCC"})["outcome"]
        == "ACCEPTED"
    )
    rej = c.classify(
        {"message_type": "pacs.002", "status": "RJCT", "reason_code": "AM04"}
    )
    assert rej["outcome"] == "REJECTED" and rej["reason_text"] == "InsufficientFunds"
    ret = c.classify({"message_type": "pacs.004"})
    assert ret["outcome"] == "RETURNED" and ret["terminal"] is True
    pend = c.classify({"message_type": "pacs.002", "status": "PDNG"})
    assert pend["outcome"] == "PENDING" and pend["terminal"] is False


def test_q4_unknown_status_fails_closed():
    with pytest.raises(ShadowExtensionError):
        sx.ReturnMessageClassifier().classify(
            {"message_type": "pacs.002", "status": "ZZZZ"}
        )


# ------------------------------------------------------------------- q5
def test_q5_rail_cutoff_window():
    cal = sx.RailCutoffCalendar()
    inside = cal.evaluate(
        rail_id="samos-rtgs",
        open_hhmm="06:00",
        close_hhmm="16:30",
        at="2026-07-23T10:00:00Z",
    )
    assert inside["in_window"] is True and inside["always_open"] is False
    outside = cal.evaluate(
        rail_id="samos-rtgs",
        open_hhmm="06:00",
        close_hhmm="16:30",
        at="2026-07-23T20:00:00Z",
    )
    assert outside["in_window"] is False
    always = cal.evaluate(rail_id="internal", open_hhmm=None, close_hhmm=None)
    assert always["always_open"] is True and always["in_window"] is True


def test_q5_wrap_midnight_and_bad_hhmm():
    cal = sx.RailCutoffCalendar()
    wrap = cal.evaluate(
        rail_id="x", open_hhmm="22:00", close_hhmm="02:00", at="2026-07-23T23:30:00Z"
    )
    assert wrap["in_window"] is True and wrap["wraps_midnight"] is True
    with pytest.raises(ShadowExtensionError):
        cal.evaluate(rail_id="x", open_hhmm="notatime", close_hhmm="02:00")


# ------------------------------------------------------------------- q6
def test_q6_exception_aging_buckets():
    now = "2026-07-23T12:00:00Z"
    b = sx.ExceptionAgingBuckets()
    out = b.bucketize(
        [
            {
                "id": "C1",
                "opened_at": "2026-07-23T11:30:00Z",
                "severity": "HIGH",
            },  # 30m
            {
                "id": "C2",
                "opened_at": "2026-07-23T09:00:00Z",
                "severity": "MEDIUM",
            },  # 3h
            {"id": "C3", "opened_at": "2026-07-22T06:00:00Z", "severity": "LOW"},  # 30h
            {
                "id": "C4",
                "opened_at": "2026-07-20T06:00:00Z",
                "status": "RESOLVED",
            },  # skip
        ],
        at=now,
    )
    assert out["open_case_count"] == 3
    assert out["buckets"]["0-1h"]["count"] == 1
    assert out["buckets"]["1-4h"]["count"] == 1
    assert out["buckets"][">24h"]["count"] == 1
    assert out["oldest_open"]["id"] == "C3"


def test_q6_future_opened_fails_closed():
    with pytest.raises(ShadowExtensionError):
        sx.ExceptionAgingBuckets().bucketize(
            [{"id": "C1", "opened_at": "2026-07-23T13:00:00Z"}],
            at="2026-07-23T12:00:00Z",
        )


# ------------------------------------------------------------------- q7
def test_q7_deadletter_forecast():
    f = sx.RecoveryDeadLetterForecast(base_backoff_seconds=5)
    out = f.forecast(
        [
            {"id": "I1", "attempts": 3, "max_attempts": 3},  # deadletters now
            {
                "id": "I2",
                "attempts": 1,
                "max_attempts": 3,
            },  # 2 remaining: 5*2^1 + 5*2^2 = 10+20=30
        ]
    )
    assert out["will_deadletter_now"] == 1
    i2 = [l for l in out["lines"] if l["id"] == "I2"][0]
    assert i2["remaining_attempts"] == 2
    assert i2["projected_backoff_seconds"] == 30


def test_q7_bad_max_attempts_fails_closed():
    with pytest.raises(ShadowExtensionError):
        sx.RecoveryDeadLetterForecast().forecast(
            [{"id": "I", "attempts": 0, "max_attempts": 0}]
        )


# ------------------------------------------------------------------- q8
def test_q8_sweep_to_core_conserves():
    p = sx.SweepToCorePlanner()
    out = p.plan(
        [
            {"account_id": "CORE", "domain": "TREASURY_CORE", "balance": "1000"},
            {
                "account_id": "SET",
                "domain": "SETTLEMENT_OUT",
                "balance": "500",
                "floor": "100",
            },
            {
                "account_id": "OPS",
                "domain": "CORPORATE_OPS",
                "balance": "300",
                "floor": "0",
            },
            {"account_id": "PAY", "domain": "PAYROLL", "balance": "900"},  # ring-fenced
        ],
        currency="USD",
    )
    # sweep = (500-100) + (300-0) = 700; payroll excluded
    assert out["swept_total"] == "700"
    assert out["core_account"] == "CORE"
    assert all(l["from_domain"] != "PAYROLL" for l in out["legs"])
    assert out["core_credit"] == "700"
    assert out["anchor"].startswith("KID-SWEEP-SHADOW-")


def test_q8_bad_currency_fails_closed():
    with pytest.raises(ShadowExtensionError):
        sx.SweepToCorePlanner().plan(
            [{"account_id": "A", "domain": "CORPORATE_OPS", "balance": "1"}],
            currency="US",
        )


# ------------------------------------------------------------------- q9
def test_q9_multicurrency_funding_rollup():
    r = sx.MultiCurrencyFundingRollup()
    out = r.rollup(
        [
            {"currency": "USD", "need": "1000", "funded": "1000", "shortfall": "0"},
            {"currency": "ZAR", "need": "500", "funded": "300", "shortfall": "200"},
        ]
    )
    assert out["fully_funded"] is False
    assert out["overall_shortfall"] == "200"
    assert out["by_currency"]["USD"]["fully_funded"] is True
    assert out["by_currency"]["ZAR"]["fully_funded"] is False


def test_q9_empty_fails_closed():
    with pytest.raises(ShadowExtensionError):
        sx.MultiCurrencyFundingRollup().rollup([])


# ------------------------------------------------------------------- q10
def test_q10_lcr_pass_and_fail():
    lcr = sx.LiquidityCoverageRatio()
    # HQLA 1000, outflows 1000, inflows 0 -> net 1000 -> LCR 1.0 -> pass at 1.0
    ok = lcr.compute(
        hqla="1000", outflows="1000", inflows="0", threshold="1.0", currency="USD"
    )
    assert ok["lcr"] == "1.0000" and ok["passes"] is True
    # inflow cap: inflows 900 capped at 750 -> net 250 -> LCR 1000/250=4.0
    capped = lcr.compute(hqla="1000", outflows="1000", inflows="900")
    assert capped["capped_inflows"] == "750.00" and capped["lcr"] == "4.0000"
    # fail
    bad = lcr.compute(hqla="500", outflows="1000", inflows="0", threshold="1.0")
    assert bad["passes"] is False


def test_q10_bad_threshold_fails_closed():
    with pytest.raises(ShadowExtensionError):
        sx.LiquidityCoverageRatio().compute(hqla="1", outflows="1", threshold="0")


# ------------------------------------------------------------------- q11
def test_q11_consolidated_early_warning():
    c = sx.ConsolidatedEarlyWarning()
    out = c.consolidate(
        [
            {"kind": "PROJECTED_SHORTFALL", "severity": "CRITICAL", "currency": "USD"},
            {"kind": "BUFFER_GAP", "severity": "WARNING", "currency": "ZAR"},
            {"kind": "SWEEP_FAILURE", "severity": "WARNING"},
        ]
    )
    assert out["highest_severity"] == "CRITICAL"
    assert out["posture"] == "CRITICAL"
    assert out["by_severity"]["WARNING"] == 2
    assert out["by_currency"]["USD"] == 1


def test_q11_empty_is_clear_and_bad_sev_fails():
    c = sx.ConsolidatedEarlyWarning()
    assert c.consolidate([])["posture"] == "CLEAR"
    with pytest.raises(ShadowExtensionError):
        c.consolidate([{"kind": "X", "severity": "MEH"}])


# ------------------------------------------------------------------- q12
def test_q12_corridor_concentration_index():
    idx = sx.CorridorConcentrationIndex()
    # single corridor -> HHI 10000 -> highly concentrated
    mono = idx.compute({"ZA-US": "1000"})
    assert mono["hhi"] == "10000.00" and mono["rating"] == "HIGHLY_CONCENTRATED"
    # even split across 4 -> each 25% -> HHI = 4*(0.25^2)*10000 = 2500 -> moderate boundary
    even = idx.compute({"A": "25", "B": "25", "C": "25", "D": "25"})
    assert even["hhi"] == "2500.00" and even["rating"] == "MODERATELY_CONCENTRATED"
    # many small -> competitive
    comp = idx.compute({str(i): "10" for i in range(10)})
    assert comp["rating"] == "COMPETITIVE"


def test_q12_empty_and_zero_total_fail_closed():
    idx = sx.CorridorConcentrationIndex()
    with pytest.raises(ShadowExtensionError):
        idx.compute({})
    with pytest.raises(ShadowExtensionError):
        idx.compute({"A": "0"})
