"""Tests for the Intraday Liquidity Position Service + Sweep executor
(services/shared/liquidity_position.py)."""

from __future__ import annotations

import os
import sys
from decimal import Decimal

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "services", "shared"))

import koreid  # noqa: E402
from liquidity_position import (  # noqa: E402
    AccountBalance,
    IntradayLiquidityService,
    LiquidityError,
    SweepExecutor,
)
from payment_domains import (  # noqa: E402
    AccountDomain,
    AccountDomainRegistry,
    DomainAccount,
    PaymentDomainPolicy,
)

_COUNTER = [0]


def _kid() -> str:
    _COUNTER[0] += 1
    return koreid.mint("ACC", "TREASURY", {"n": _COUNTER[0]})


def _acct(reg, domain: AccountDomain, currency: str = "ZAR", **kw) -> DomainAccount:
    return reg.register(
        DomainAccount(
            kore_id=_kid(),
            domain=domain,
            bank=kw.pop("bank", "FNB"),
            currency=currency,
            label=kw.pop("label", domain.value),
            **kw,
        )
    )


def _setup(currency: str = "ZAR"):
    reg = AccountDomainRegistry()
    accts = {
        AccountDomain.TREASURY_CORE: _acct(reg, AccountDomain.TREASURY_CORE, currency),
        AccountDomain.CLEARING: _acct(reg, AccountDomain.CLEARING, currency),
        AccountDomain.SWITCH_INFLOW: _acct(reg, AccountDomain.SWITCH_INFLOW, currency),
        AccountDomain.SETTLEMENT_OUT: _acct(
            reg, AccountDomain.SETTLEMENT_OUT, currency
        ),
        AccountDomain.PAYROLL: _acct(reg, AccountDomain.PAYROLL, currency),
    }
    liq = IntradayLiquidityService(reg)
    pol = PaymentDomainPolicy(reg)
    return reg, accts, liq, pol


# ---------------------------------------------------------------- balances
def test_record_balance_unknown_account_fails():
    reg, accts, liq, _ = _setup()
    with pytest.raises(Exception):
        liq.record_balance("KID-ACC-X-20260101-0000000000000000", "100")


def test_balance_negative_rejected():
    with pytest.raises(LiquidityError):
        AccountBalance(kore_id="x", available=Decimal("-1"))


def test_balance_lookup_missing():
    reg, accts, liq, _ = _setup()
    with pytest.raises(LiquidityError):
        liq.balance(accts[AccountDomain.SWITCH_INFLOW].kore_id)


# ---------------------------------------------------------------- position
def test_position_aggregates_available_trapped_prefunded():
    reg, accts, liq, _ = _setup()
    liq.record_balance(accts[AccountDomain.SWITCH_INFLOW].kore_id, "1000")
    liq.record_balance(accts[AccountDomain.SETTLEMENT_OUT].kore_id, "500", "50")
    liq.record_balance(accts[AccountDomain.TREASURY_CORE].kore_id, "9000")
    pos = liq.position("ZAR")
    # available = switch 1000 + settlement 500 + treasury 9000 (all sweepable)
    assert pos.available == Decimal("10500")
    assert pos.trapped == Decimal("50")  # locked in settlement
    assert pos.prefunded == Decimal("500")  # settlement_out available
    assert pos.by_domain["SWITCH_INFLOW"] == Decimal("1000")


def test_position_non_sweepable_counts_as_trapped():
    reg = AccountDomainRegistry()
    _acct(reg, AccountDomain.TREASURY_CORE)
    _acct(reg, AccountDomain.CLEARING)
    locked = _acct(reg, AccountDomain.SETTLEMENT_OUT, sweepable=False)
    liq = IntradayLiquidityService(reg)
    liq.record_balance(locked.kore_id, "777")
    pos = liq.position("ZAR")
    assert pos.available == Decimal("0")
    assert pos.trapped == Decimal("777")


# ---------------------------------------------------------------- buffers + idle
def test_set_buffer_negative_rejected():
    reg, accts, liq, _ = _setup()
    with pytest.raises(LiquidityError):
        liq.set_buffer(AccountDomain.SETTLEMENT_OUT, "ZAR", "-10")


def test_detect_idle_respects_buffer_and_excludes_payroll():
    reg, accts, liq, _ = _setup()
    liq.set_buffer(AccountDomain.SETTLEMENT_OUT, "ZAR", "200")
    liq.record_balance(accts[AccountDomain.SETTLEMENT_OUT].kore_id, "500")
    liq.record_balance(accts[AccountDomain.SWITCH_INFLOW].kore_id, "300")
    liq.record_balance(
        accts[AccountDomain.PAYROLL].kore_id, "999"
    )  # ring-fenced -> excluded
    liq.record_balance(accts[AccountDomain.TREASURY_CORE].kore_id, "1000")  # excluded
    idle = dict(liq.detect_idle("ZAR"))
    assert idle[accts[AccountDomain.SETTLEMENT_OUT].kore_id] == Decimal(
        "300"
    )  # 500-200 buffer
    assert idle[accts[AccountDomain.SWITCH_INFLOW].kore_id] == Decimal(
        "300"
    )  # no buffer
    assert accts[AccountDomain.PAYROLL].kore_id not in idle
    assert accts[AccountDomain.TREASURY_CORE].kore_id not in idle


def test_detect_idle_skips_non_sweepable():
    reg = AccountDomainRegistry()
    _acct(reg, AccountDomain.TREASURY_CORE)
    _acct(reg, AccountDomain.CLEARING)
    locked = _acct(reg, AccountDomain.CORPORATE_OPS, sweepable=False)
    liq = IntradayLiquidityService(reg)
    liq.record_balance(locked.kore_id, "500")
    assert liq.detect_idle("ZAR") == []


# ---------------------------------------------------------------- sweep executor
def test_sweep_plan_concentrates_via_clearing_to_core():
    reg, accts, liq, pol = _setup()
    liq.set_buffer(AccountDomain.SETTLEMENT_OUT, "ZAR", "200")
    liq.record_balance(accts[AccountDomain.SETTLEMENT_OUT].kore_id, "500")  # idle 300
    liq.record_balance(accts[AccountDomain.SWITCH_INFLOW].kore_id, "700")  # idle 700
    liq.record_balance(accts[AccountDomain.PAYROLL].kore_id, "999")  # excluded
    ex = SweepExecutor(reg, pol, liq)
    plan = ex.plan("ZAR")
    assert plan.total == Decimal("1000")  # 300 + 700
    core = accts[AccountDomain.TREASURY_CORE].kore_id
    clearing = accts[AccountDomain.CLEARING].kore_id
    # final leg concentrates clearing -> core for the full total
    assert plan.legs[-1].from_account == clearing
    assert plan.legs[-1].to_account == core
    assert plan.legs[-1].amount == Decimal("1000")
    # every operating leg targets clearing
    for leg in plan.legs[:-1]:
        assert leg.to_account == clearing
    # payroll never appears
    assert accts[AccountDomain.PAYROLL].kore_id not in plan.per_account


def test_sweep_plan_empty_when_no_idle():
    reg, accts, liq, pol = _setup()
    liq.set_buffer(AccountDomain.SWITCH_INFLOW, "ZAR", "1000")
    liq.record_balance(
        accts[AccountDomain.SWITCH_INFLOW].kore_id, "1000"
    )  # exactly buffer
    ex = SweepExecutor(reg, pol, liq)
    plan = ex.plan("ZAR")
    assert plan.total == Decimal("0")
    assert plan.legs == ()


def test_sweep_requires_treasury_core_configured():
    reg = AccountDomainRegistry()
    _acct(reg, AccountDomain.CLEARING)
    _acct(reg, AccountDomain.SWITCH_INFLOW)
    liq = IntradayLiquidityService(reg)
    pol = PaymentDomainPolicy(reg)
    ex = SweepExecutor(reg, pol, liq)
    with pytest.raises(Exception):
        ex.plan("ZAR")


def test_sweep_emits_planned_event():
    reg, accts, liq, pol = _setup()
    events = []
    liq.record_balance(accts[AccountDomain.SWITCH_INFLOW].kore_id, "100")
    ex = SweepExecutor(reg, pol, liq, event_sink=lambda t, p: events.append((t, p)))
    ex.plan("ZAR")
    assert any(t == "liquidity.sweep.planned" for t, _ in events)
