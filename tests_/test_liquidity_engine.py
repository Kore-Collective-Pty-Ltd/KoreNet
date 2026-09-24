"""Tests for the Liquidity Engine (services/shared/liquidity_engine.py)."""

from __future__ import annotations

import os
import sys
from decimal import Decimal

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "services", "shared"))

import koreid  # noqa: E402
import liquidity_engine as le  # noqa: E402
from liquidity_engine import Asset, LiquidityEngine, LiquidityError  # noqa: E402


def _kid(sym="A"):
    return koreid.mint("AST", "TREASURY", {"s": sym})


def _asset(**kw):
    d = {
        "kore_id": _kid(kw.get("symbol", "A")),
        "symbol": "A",
        "currency": "USD",
        "amount": "1000",
        "classification": "CASH",
        "verified": True,
        "encumbered": False,
    }
    d.update(kw)
    return Asset.from_dict(d)


def test_enforce_koreid():
    eng = LiquidityEngine()
    with pytest.raises(LiquidityError):
        eng.add_asset(
            Asset.from_dict(
                {"kore_id": "bad", "symbol": "A", "currency": "USD", "amount": "1"}
            )
        )


def test_haircut_applied():
    eng = LiquidityEngine()
    # GOLD haircut 0.10 -> eligible = 1000 * 0.9 = 900
    a = _asset(classification="GOLD", amount="1000")
    assert eng.eligible_value(a) == Decimal("900.0")
    # CASH haircut 0 -> full value
    assert eng.eligible_value(_asset(classification="CASH", amount="1000")) == Decimal(
        "1000"
    )


def test_only_verified_unencumbered_enter():
    eng = LiquidityEngine()
    eng.add_asset(
        _asset(symbol="ok", currency="USD", amount="1000", classification="CASH")
    )
    eng.add_asset(
        _asset(
            symbol="enc", currency="USD", amount="500", verified=True, encumbered=True
        )
    )
    eng.add_asset(
        _asset(
            symbol="unv", currency="USD", amount="500", verified=False, encumbered=False
        )
    )
    r = eng.run()
    assert len(r["classified"]) == 1
    reasons = {e["reason"] for e in r["excluded"]}
    assert reasons == {"encumbered", "unverified"}
    assert Decimal(r["pools"]["USD"]) == Decimal("1000")  # only the eligible asset


def test_pools_pairs_release_optimisation():
    eng = LiquidityEngine()
    eng.add_asset(
        _asset(symbol="u", currency="USD", amount="1000", classification="CASH")
    )
    eng.add_asset(
        _asset(symbol="e", currency="EUR", amount="2000", classification="CASH")
    )
    eng.add_asset(
        _asset(symbol="z", currency="ZAR", amount="4000", classification="CASH")
    )
    r = eng.run()
    assert {k: Decimal(v) for k, v in r["pools"].items()} == {
        "USD": Decimal("1000"),
        "EUR": Decimal("2000"),
        "ZAR": Decimal("4000"),
    }
    assert set(r["pairs"]) == {"EUR/USD", "EUR/ZAR", "USD/ZAR"}
    # 1% release per pool
    assert {k: Decimal(v) for k, v in r["release"].items()} == {
        "USD": Decimal("10"),
        "EUR": Decimal("20"),
        "ZAR": Decimal("40"),
    }
    assert Decimal(r["total_release"]) == Decimal("70")
    # optimisation distributes total_release across pairs by min-depth weight;
    # allocations must sum back to total_release.
    assert sum(Decimal(v) for v in r["optimisation"].values()) == Decimal(
        r["total_release"]
    )


def test_optimisation_depth_weighted():
    eng = LiquidityEngine()
    eng.add_asset(
        _asset(symbol="u", currency="USD", amount="1000", classification="CASH")
    )
    eng.add_asset(
        _asset(symbol="e", currency="EUR", amount="1000", classification="CASH")
    )
    r = eng.run()
    # single pair -> gets the entire release
    assert list(r["optimisation"].keys()) == ["EUR/USD"]
    assert Decimal(r["optimisation"]["EUR/USD"]) == Decimal(r["total_release"])


def test_empty_engine():
    r = LiquidityEngine().run()
    assert r["classified"] == [] and r["pools"] == {} and r["total_release"] == "0"


def test_negative_amount_rejected():
    eng = LiquidityEngine()
    with pytest.raises(LiquidityError):
        eng.add_asset(_asset(amount="-5"))
