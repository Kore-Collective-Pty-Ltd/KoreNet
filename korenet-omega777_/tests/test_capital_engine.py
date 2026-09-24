"""Tests for Omega777 Capital Engine."""

from decimal import Decimal

from services.capital_engine import CapitalEngine, FeeSource


def test_fee_recording():
    engine = CapitalEngine()
    engine.record_fee(FeeSource.TRADING, Decimal("10000"))
    engine.record_fee(FeeSource.SPREAD, Decimal("5000"))

    status = engine.get_status()
    assert status["total_fees_earned_usd"] == "15000"


def test_reinvestment_split():
    engine = CapitalEngine(reinvestment_ratio=Decimal("0.80"))
    engine.record_fee(FeeSource.TRADING, Decimal("100_000"))

    reinvested, operational = engine.process_reinvestment()

    assert reinvested == Decimal("80000.00")
    assert operational == Decimal("20000.00")


def test_no_double_reinvestment():
    engine = CapitalEngine()
    engine.record_fee(FeeSource.CORRIDOR, Decimal("50000"))
    engine.process_reinvestment()

    # Second call should yield zero
    reinvested, operational = engine.process_reinvestment()
    assert reinvested == Decimal("0")
    assert operational == Decimal("0")
