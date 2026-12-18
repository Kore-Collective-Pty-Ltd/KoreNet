"""Tests for hardening tier 3: collateralised credit (E083), staking/slashing
(E084), and multilateral netting (E085).

Covers services/shared/collateral_credit.py, staking.py, netting.py.
"""

from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "services", "shared"))

import collateral_credit as cc  # noqa: E402
import koreid  # noqa: E402
import monetary_ledger as ml  # noqa: E402
import netting as nt  # noqa: E402
import staking as st  # noqa: E402

FIXED = datetime(2026, 7, 4, 12, 0, 0, tzinfo=timezone.utc)


def _kid(n: str) -> str:
    return koreid.mint("ACC", "LEDGER", {"a": n}, when=FIXED)


class _Clock:
    def __init__(self, t):
        self.t = t

    def __call__(self):
        return self.t

    def advance(self, d):
        self.t = self.t + d


def _ledger(clock=None):
    return ml.MonetaryLedger("LIFE", 100_000_000, clock=clock or (lambda: FIXED))


# ---- collateralised credit (E083) -----------------------------------------


def _engine(clock=None, reputation_fn=None):
    clock = clock or (lambda: FIXED)
    led = _ledger(clock)
    pool = _kid("pool")
    led.mint(pool, "100000.00", "fund")
    engine = cc.CreditEngine(
        led, pool, clock=clock, reputation_fn=reputation_fn, rate_bps_per_day=10
    )
    return engine, led, pool


def test_credit_open_locks_collateral_and_draws():
    engine, led, pool = _engine()
    borrower = _kid("borrower")
    led.mint(borrower, "1000.00", "c0")
    loan = engine.open(borrower, "1000.00", "400.00", "c1")  # 40% LTV < 50% base
    # collateral locked, draw received
    assert led.balance(borrower) == Decimal("400.00")
    assert loan.principal == Decimal("400.00")


def test_credit_rejects_over_ltv():
    engine, led, pool = _engine()
    borrower = _kid("borrower")
    led.mint(borrower, "1000.00", "c0")
    with pytest.raises(cc.CreditError, match="max LTV"):
        engine.open(borrower, "1000.00", "600.00", "c1")  # 60% > 50% base


def test_credit_reputation_raises_ltv():
    scores = {}
    engine, led, pool = _engine(reputation_fn=lambda e: scores.get(e, Decimal(0)))
    borrower = _kid("borrower")
    scores[borrower] = Decimal("1000")  # max reputation -> +20% LTV (=70%)
    led.mint(borrower, "1000.00", "c0")
    loan = engine.open(borrower, "1000.00", "650.00", "c1")  # 65% allowed now
    assert loan.max_ltv_bps == 7000


def test_credit_accrues_interest():
    clock = _Clock(FIXED)
    engine, led, pool = _engine(clock)
    borrower = _kid("borrower")
    led.mint(borrower, "1000.00", "c0")
    loan = engine.open(borrower, "1000.00", "400.00", "c1")
    clock.advance(timedelta(days=10))
    engine.accrue(loan.id)
    # 400 * 0.10%/day * 10 days = 4.00
    assert engine.get(loan.id).accrued_interest == Decimal("4.00")


def test_credit_full_repay_returns_collateral():
    engine, led, pool = _engine()
    borrower = _kid("borrower")
    led.mint(borrower, "1000.00", "c0")
    loan = engine.open(borrower, "1000.00", "400.00", "c1")
    # borrower has 400 drawn; repay 400 (no interest, same instant)
    engine.repay(loan.id, "400.00")
    assert engine.get(loan.id).status == "REPAID"
    assert led.balance(borrower) == Decimal("1000.00")  # collateral back


def test_credit_liquidation_when_unhealthy():
    clock = _Clock(FIXED)
    engine, led, pool = _engine(clock)
    borrower = _kid("borrower")
    led.mint(borrower, "1000.00", "c0")
    loan = engine.open(borrower, "1000.00", "490.00", "c1")  # 49% LTV
    # accrue heavy interest to push LTV past 80% liquidation threshold
    clock.advance(timedelta(days=700))  # 490 * 0.1% * 700 = 343 interest
    engine.accrue(loan.id)
    assert engine.health_factor_bps(loan.id) >= loan.liquidation_ltv_bps
    engine.liquidate(loan.id)
    assert engine.get(loan.id).status == "LIQUIDATED"


def test_credit_cannot_liquidate_healthy():
    engine, led, pool = _engine()
    borrower = _kid("borrower")
    led.mint(borrower, "1000.00", "c0")
    loan = engine.open(borrower, "1000.00", "400.00", "c1")
    with pytest.raises(cc.CreditError, match="healthy"):
        engine.liquidate(loan.id)


# ---- staking / slashing (E084) --------------------------------------------


def _pool(clock=None):
    clock = clock or (lambda: FIXED)
    led = _ledger(clock)
    reward_pool = _kid("rewards")
    led.mint(reward_pool, "10000.00", "fund")
    pool = st.StakingPool(
        led, reward_pool, bonding_period=timedelta(days=7), clock=clock
    )
    return pool, led, reward_pool


def test_stake_locks_funds():
    pool, led, rp = _pool()
    staker = _kid("staker")
    led.mint(staker, "500.00", "c0")
    stk = pool.stake(staker, "300.00", "c1")
    assert led.balance(staker) == Decimal("200.00")
    assert stk.amount == Decimal("300.00")


def test_reward_distribution():
    pool, led, rp = _pool()
    staker = _kid("staker")
    led.mint(staker, "500.00", "c0")
    stk = pool.stake(staker, "300.00", "c1")
    pool.distribute_reward(stk.id, "15.00")
    assert pool.get(stk.id).rewards == Decimal("15.00")


def test_slash_penalises_stake():
    pool, led, rp = _pool()
    staker = _kid("staker")
    led.mint(staker, "500.00", "c0")
    stk = pool.stake(staker, "300.00", "c1")
    pool.slash(stk.id, 1000, "double-sign")  # 10%
    assert pool.get(stk.id).amount == Decimal("270.00")


def test_unstake_blocked_during_bonding():
    clock = _Clock(FIXED)
    pool, led, rp = _pool(clock)
    staker = _kid("staker")
    led.mint(staker, "500.00", "c0")
    stk = pool.stake(staker, "300.00", "c1")
    with pytest.raises(st.StakingError, match="bonding period"):
        pool.unstake(stk.id)


def test_unstake_returns_stake_plus_rewards():
    clock = _Clock(FIXED)
    pool, led, rp = _pool(clock)
    staker = _kid("staker")
    led.mint(staker, "500.00", "c0")
    stk = pool.stake(staker, "300.00", "c1")
    pool.distribute_reward(stk.id, "20.00")
    clock.advance(timedelta(days=8))
    pool.unstake(stk.id)
    assert pool.get(stk.id).status == "UNSTAKED"
    # 200 remaining + 300 stake + 20 reward
    assert led.balance(staker) == Decimal("520.00")


# ---- multilateral netting (E085) ------------------------------------------


def test_netting_reduces_gross_to_net():
    a, b, c = _kid("a"), _kid("b"), _kid("c")
    engine = nt.NettingEngine()
    # a->b 100, b->c 100, c->a 60 : net a -40, b 0, c +40
    obligations = [
        nt.Obligation(a, b, Decimal("100")),
        nt.Obligation(b, c, Decimal("100")),
        nt.Obligation(c, a, Decimal("60")),
    ]
    result = engine.net(obligations)
    assert result.gross_total == Decimal("260")
    assert result.net_positions[a] == Decimal("-40")
    assert result.net_positions[b] == Decimal("0")
    assert result.net_positions[c] == Decimal("40")
    # single net transfer a->c 40
    assert result.net_total == Decimal("40")
    assert len(result.transfers) == 1
    assert result.transfers[0].payer == a
    assert result.transfers[0].payee == c
    assert result.transfers[0].amount == Decimal("40")


def test_netting_conservation_and_clearing():
    parties = [_kid(f"p{i}") for i in range(4)]
    engine = nt.NettingEngine()
    obligations = [
        nt.Obligation(parties[0], parties[1], Decimal("50")),
        nt.Obligation(parties[1], parties[2], Decimal("30")),
        nt.Obligation(parties[2], parties[3], Decimal("20")),
        nt.Obligation(parties[3], parties[0], Decimal("10")),
    ]
    result = engine.net(obligations)
    assert sum(result.net_positions.values(), Decimal(0)) == Decimal("0")
    # transfers clear every net position (engine asserts this internally too)
    cleared = {}
    for t in result.transfers:
        cleared[t.payer] = cleared.get(t.payer, Decimal(0)) - t.amount
        cleared[t.payee] = cleared.get(t.payee, Decimal(0)) + t.amount
    for p, pos in result.net_positions.items():
        assert cleared.get(p, Decimal(0)) == pos


def test_netting_self_obligation_rejected():
    a = _kid("a")
    engine = nt.NettingEngine()
    with pytest.raises(nt.NettingError, match="differ"):
        engine.net([nt.Obligation(a, a, Decimal("10"))])


def test_netting_empty_rejected():
    engine = nt.NettingEngine()
    with pytest.raises(nt.NettingError, match="at least one"):
        engine.net([])
