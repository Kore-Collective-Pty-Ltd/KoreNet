"""Tests for the Treasury-Securities Overlay (bonds / NCDs / T-bills).

Covers the securities backlog added to the treasury clearing core:
inventory registry (#67), instrument position + accrued interest (#68),
liquidity / haircut engine (#69), maturity ladder + reinvestment (#70), and
the forecast bridge that feeds maturities/coupons into liquidity forecasting (#71).
"""

from __future__ import annotations

from datetime import date

import pytest

from korenet_infrastructure.treasury_clearing.errors import (
    InstrumentEncumberedError,
    SecuritiesValidationError,
)
from korenet_infrastructure.treasury_clearing.forecasting import CashFlowDirection
from korenet_infrastructure.treasury_clearing.securities import (
    CouponPayment,
    EncumbranceState,
    InstrumentPositionService,
    InstrumentType,
    LiquidityClass,
    MaturityLadderService,
    SecuritiesForecastBridge,
    SecuritiesInstrument,
    SecuritiesInventoryRegistry,
)


def _bond(**kw) -> SecuritiesInstrument:
    base = dict(
        instrument_id=kw.pop("instrument_id", "BOND-1"),
        instrument_type=InstrumentType.BOND,
        issuer=kw.pop("issuer", "SARB"),
        currency=kw.pop("currency", "ZAR"),
        face_value_minor=kw.pop("face_value_minor", 1_000_00),
        issue_date=kw.pop("issue_date", date(2026, 1, 1)),
        maturity_date=kw.pop("maturity_date", date(2027, 1, 1)),
        liquidity_class=kw.pop("liquidity_class", LiquidityClass.HQLA_L2A),
    )
    base.update(kw)
    return SecuritiesInstrument(**base)


# ------------------------------------------------------------- validation
def test_face_value_must_be_positive():
    with pytest.raises(SecuritiesValidationError):
        _bond(face_value_minor=0)


def test_maturity_after_issue():
    with pytest.raises(SecuritiesValidationError):
        _bond(issue_date=date(2027, 1, 1), maturity_date=date(2026, 1, 1))


def test_tbill_rejects_coupon():
    with pytest.raises(SecuritiesValidationError):
        SecuritiesInstrument(
            instrument_id="TB-1",
            instrument_type=InstrumentType.TBILL,
            issuer="NT",
            currency="ZAR",
            face_value_minor=1000,
            issue_date=date(2026, 1, 1),
            maturity_date=date(2026, 4, 1),
            coupon_rate_bps=500,
        )


def test_enum_coerce_invalid():
    with pytest.raises(SecuritiesValidationError):
        InstrumentType.coerce("SHARE")
    with pytest.raises(SecuritiesValidationError):
        LiquidityClass.coerce("HQLA_L9")


# --------------------------------------------------------------- registry
def test_registry_register_and_lookup():
    reg = SecuritiesInventoryRegistry()
    reg.register(_bond(instrument_id="B1"))
    reg.register(
        _bond(
            instrument_id="TB1", instrument_type=InstrumentType.TBILL, coupon_rate_bps=0
        )
    )
    assert reg.get("B1").instrument_id == "B1"
    assert len(reg.by_currency("ZAR")) == 2
    assert len(reg.by_type(InstrumentType.TBILL)) == 1


def test_registry_rejects_type_reclassification():
    reg = SecuritiesInventoryRegistry()
    reg.register(_bond(instrument_id="X"))
    with pytest.raises(SecuritiesValidationError):
        reg.register(_bond(instrument_id="X", instrument_type=InstrumentType.NCD))


def test_registry_get_missing():
    reg = SecuritiesInventoryRegistry()
    with pytest.raises(SecuritiesValidationError):
        reg.get("nope")


# ------------------------------------------------------------- haircut / liquidity
def test_liquidity_value_applies_haircut():
    reg = SecuritiesInventoryRegistry()
    inst = reg.register(
        _bond(face_value_minor=1_000_000, liquidity_class=LiquidityClass.HQLA_L2A)
    )
    svc = InstrumentPositionService(reg)
    # L2A default 1500 bps -> 85%
    assert svc.liquidity_value_minor(inst) == 850_000


def test_l1_zero_haircut_and_non_hqla_zero_value():
    reg = SecuritiesInventoryRegistry()
    l1 = reg.register(
        _bond(
            instrument_id="L1",
            face_value_minor=500,
            liquidity_class=LiquidityClass.HQLA_L1,
        )
    )
    non = reg.register(
        _bond(
            instrument_id="N",
            face_value_minor=500,
            liquidity_class=LiquidityClass.NON_HQLA,
        )
    )
    svc = InstrumentPositionService(reg)
    assert svc.liquidity_value_minor(l1) == 500
    assert svc.liquidity_value_minor(non) == 0


def test_encumbered_contributes_no_liquidity():
    reg = SecuritiesInventoryRegistry()
    inst = reg.register(
        _bond(
            face_value_minor=1000,
            liquidity_class=LiquidityClass.HQLA_L1,
            encumbrance=EncumbranceState.PLEDGED,
        )
    )
    svc = InstrumentPositionService(reg)
    assert svc.liquidity_value_minor(inst) == 0


def test_pledged_has_collateral_value_encumbered_raises():
    reg = SecuritiesInventoryRegistry()
    pledged = reg.register(
        _bond(
            instrument_id="P",
            face_value_minor=1000,
            liquidity_class=LiquidityClass.HQLA_L1,
            encumbrance=EncumbranceState.PLEDGED,
        )
    )
    enc = reg.register(
        _bond(
            instrument_id="E",
            face_value_minor=1000,
            encumbrance=EncumbranceState.ENCUMBERED,
        )
    )
    svc = InstrumentPositionService(reg)
    assert svc.collateral_value_minor(pledged) == 1000  # L1, pledged still collateral
    with pytest.raises(InstrumentEncumberedError):
        svc.collateral_value_minor(enc)


def test_set_haircut_out_of_range():
    reg = SecuritiesInventoryRegistry()
    svc = InstrumentPositionService(reg)
    with pytest.raises(SecuritiesValidationError):
        svc.set_haircut(LiquidityClass.HQLA_L1, 20000)


# --------------------------------------------------------------- accrued interest
def test_accrued_interest_linear():
    inst = _bond(
        face_value_minor=3_650_000,  # face
        coupon_rate_bps=1000,  # 10% annual
        issue_date=date(2026, 1, 1),
        maturity_date=date(2027, 1, 1),
    )
    # 10% of 3,650,000 = 365,000/yr; 100 days -> 365,000*100/365 = 100,000
    assert inst.accrued_interest_minor(date(2026, 4, 11)) == 100_000


def test_accrued_zero_for_zero_coupon():
    inst = _bond(coupon_rate_bps=0)
    assert inst.accrued_interest_minor(date(2026, 6, 1)) == 0


# --------------------------------------------------------------- position
def test_position_aggregates():
    reg = SecuritiesInventoryRegistry()
    reg.register(
        _bond(
            instrument_id="A",
            face_value_minor=1_000_000,
            liquidity_class=LiquidityClass.HQLA_L1,
        )
    )
    reg.register(
        _bond(
            instrument_id="B",
            face_value_minor=2_000_000,
            liquidity_class=LiquidityClass.HQLA_L2B,
        )
    )  # 5000 bps -> 50%
    reg.register(
        _bond(
            instrument_id="C",
            face_value_minor=500_000,
            encumbrance=EncumbranceState.ENCUMBERED,
            reserve=True,
        )
    )
    svc = InstrumentPositionService(reg)
    pos = svc.position("ZAR", date(2026, 6, 1))
    assert pos.total_face_minor == 3_500_000
    assert pos.free_face_minor == 3_000_000
    assert pos.encumbered_face_minor == 500_000
    assert pos.reserve_face_minor == 500_000
    # liquidity = L1 1,000,000 + L2B 1,000,000 (50% of 2,000,000)
    assert pos.total_liquidity_value_minor == 2_000_000
    assert pos.liquidity_value_by_class["HQLA_L1"] == 1_000_000
    assert pos.instrument_count == 3


# --------------------------------------------------------------- maturity ladder
def test_maturity_ladder_buckets_and_reinvestment():
    reg = SecuritiesInventoryRegistry()
    as_of = date(2026, 6, 1)
    reg.register(
        _bond(instrument_id="near", maturity_date=date(2026, 6, 5))
    )  # 4d -> <=7
    reg.register(
        _bond(instrument_id="mid", maturity_date=date(2026, 8, 1))
    )  # ~61d -> <=90
    reg.register(_bond(instrument_id="far", maturity_date=date(2028, 1, 1)))  # beyond
    ladder = MaturityLadderService(reg).build("ZAR", as_of)
    labels = {b.label: b for b in ladder.buckets}
    assert labels["<=7d"].count == 1
    assert labels["<=90d"].count == 1
    assert ladder.buckets[-1].count == 1  # beyond bucket
    assert "near" in ladder.reinvestment_candidates
    assert "far" not in ladder.reinvestment_candidates


def test_maturity_ladder_skips_already_matured():
    reg = SecuritiesInventoryRegistry()
    reg.register(
        _bond(
            instrument_id="old",
            issue_date=date(2025, 1, 1),
            maturity_date=date(2026, 1, 1),
        )
    )
    ladder = MaturityLadderService(reg).build("ZAR", date(2026, 6, 1))
    assert sum(b.count for b in ladder.buckets) == 0


# --------------------------------------------------------------- forecast bridge
def test_forecast_bridge_emits_maturity_and_coupon_inflows():
    reg = SecuritiesInventoryRegistry()
    reg.register(
        _bond(
            instrument_id="B",
            face_value_minor=1_000_000,
            issue_date=date(2026, 1, 1),
            maturity_date=date(2026, 6, 30),
            coupon_rate_bps=1000,
            coupons=(CouponPayment(date(2026, 6, 15), 50_000),),
        )
    )
    bridge = SecuritiesForecastBridge(reg)
    events = bridge.events("ZAR", date(2026, 6, 1), horizon_days=40)
    assert len(events) == 2
    assert all(e.direction is CashFlowDirection.INFLOW for e in events)
    assert all(e.domain == "SECURITIES" for e in events)
    amounts = sorted(e.amount_minor for e in events)
    assert amounts == [50_000, 1_000_000]


def test_forecast_bridge_excludes_encumbered_and_out_of_horizon():
    reg = SecuritiesInventoryRegistry()
    reg.register(
        _bond(
            instrument_id="enc",
            maturity_date=date(2026, 6, 10),
            encumbrance=EncumbranceState.PLEDGED,
        )
    )
    reg.register(_bond(instrument_id="far", maturity_date=date(2027, 1, 1)))
    bridge = SecuritiesForecastBridge(reg)
    events = bridge.events("ZAR", date(2026, 6, 1), horizon_days=30)
    assert events == []


def test_forecast_bridge_negative_horizon_raises():
    reg = SecuritiesInventoryRegistry()
    bridge = SecuritiesForecastBridge(reg)
    with pytest.raises(SecuritiesValidationError):
        bridge.events("ZAR", date(2026, 6, 1), horizon_days=-1)


def test_schedule_into_records_events():
    reg = SecuritiesInventoryRegistry()
    reg.register(_bond(instrument_id="B", maturity_date=date(2026, 6, 10)))

    class _Recorder:
        def __init__(self):
            self.scheduled = []

        def schedule(self, ev):
            self.scheduled.append(ev)
            return ev

    rec = _Recorder()
    bridge = SecuritiesForecastBridge(reg)
    out = bridge.schedule_into(rec, "ZAR", date(2026, 6, 1), horizon_days=30)
    assert len(out) == 1
    assert len(rec.scheduled) == 1
