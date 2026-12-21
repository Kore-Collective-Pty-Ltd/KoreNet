"""Tests for Phase-3 Wave 13 — execution / resiliency cluster.

Covers:
  * #41 exchange / AMM adapter hardening (amm_adapter)
  * #43 multi-region validator resiliency (validator_resiliency)
  * #44 forward-only compensating settlement (compensating_settlement)
"""

from __future__ import annotations

import pytest

from korenet_infrastructure.sovereign_crypto_core import (
    AmmAdapter,
    AmmAdapterError,
    AmmPool,
    CompensatingSettlementError,
    CompensationEngine,
    Direction,
    SettlementEntry,
    Validator,
    ValidatorResiliencyError,
    ValidatorSet,
)

# --------------------------------------------------------------------------- #
# #41 AMM adapter
# --------------------------------------------------------------------------- #


def _adapter() -> AmmAdapter:
    a = AmmAdapter()
    a.register_pool(AmmPool("p1", "USDC", "ETH", 1_000_000, 500_000, fee_bps=30))
    return a


def test_quote_constant_product_out_positive():
    a = _adapter()
    q = a.quote("p1", "USDC", 10_000)
    assert q.asset_out == "ETH"
    assert q.amount_out_minor > 0
    # fee = 10000 * 30 / 10000 = 30
    assert q.fee_minor == 30
    assert q.price_impact_bps >= 0


def test_quote_larger_trade_more_impact():
    a = _adapter()
    small = a.quote("p1", "USDC", 10_000)
    big = a.quote("p1", "USDC", 100_000)
    assert big.price_impact_bps > small.price_impact_bps


def test_execute_swap_updates_reserves_and_logs():
    a = _adapter()
    r = a.execute_swap("p1", "USDC", 10_000, min_amount_out_minor=1)
    assert r.new_reserve_in_minor == 1_010_000
    assert r.new_reserve_out_minor == 500_000 - r.quote.amount_out_minor
    assert r.command_seq == 0
    assert a.verify_command_log() is True


def test_execute_swap_slippage_breach_fails_closed():
    a = _adapter()
    q = a.quote("p1", "USDC", 10_000)
    with pytest.raises(AmmAdapterError):
        a.execute_swap(
            "p1", "USDC", 10_000, min_amount_out_minor=q.amount_out_minor + 1
        )


def test_execute_swap_signed_log():
    a = _adapter()
    calls = {}

    def signer(payload: str) -> str:
        calls["payload"] = payload
        return "sig-" + payload[:8]

    r = a.execute_swap("p1", "USDC", 5_000, 1, signer=signer)
    assert r.signature is not None
    assert calls["payload"]
    assert a.verify_command_log()


def test_signer_empty_fails_closed():
    a = _adapter()
    with pytest.raises(AmmAdapterError):
        a.execute_swap("p1", "USDC", 5_000, 1, signer=lambda _p: "")


def test_signer_exception_fails_closed():
    a = _adapter()

    def boom(_p):
        raise RuntimeError("hsm")

    with pytest.raises(AmmAdapterError):
        a.execute_swap("p1", "USDC", 5_000, 1, signer=boom)


def test_quote_unknown_pool_fails_closed():
    a = _adapter()
    with pytest.raises(AmmAdapterError):
        a.quote("nope", "USDC", 1)


def test_quote_unknown_asset_fails_closed():
    a = _adapter()
    with pytest.raises(AmmAdapterError):
        a.quote("p1", "DAI", 1)


def test_quote_nonpositive_amount_rejected():
    a = _adapter()
    with pytest.raises(AmmAdapterError):
        a.quote("p1", "USDC", 0)


def test_duplicate_pool_rejected():
    a = _adapter()
    with pytest.raises(AmmAdapterError):
        a.register_pool(AmmPool("p1", "USDC", "ETH", 1, 1, 1))


def test_pool_validation():
    with pytest.raises(AmmAdapterError):
        AmmPool("p", "USDC", "USDC", 1, 1, 1)  # same asset
    with pytest.raises(AmmAdapterError):
        AmmPool("p", "USDC", "ETH", 0, 1, 1)  # zero reserve
    with pytest.raises(AmmAdapterError):
        AmmPool("p", "USDC", "ETH", 1, 1, 10_000)  # fee too high


def test_best_pool_prefers_depth():
    a = _adapter()
    a.register_pool(AmmPool("p2", "USDC", "ETH", 5_000_000, 2_500_000, fee_bps=30))
    assert a.best_pool("USDC", "ETH") == "p2"
    assert a.best_pool("ETH", "USDC") == "p2"  # order independent


def test_best_pool_unknown_pair_fails_closed():
    a = _adapter()
    with pytest.raises(AmmAdapterError):
        a.best_pool("BTC", "XRP")


# --------------------------------------------------------------------------- #
# #43 validator resiliency
# --------------------------------------------------------------------------- #


def _set() -> ValidatorSet:
    vs = ValidatorSet(required_weight=3, min_regions=2)
    vs.register(Validator("v1", "eu", 2))
    vs.register(Validator("v2", "us", 2))
    vs.register(Validator("v3", "af", 2))
    return vs


def test_quorum_met_across_regions():
    vs = _set()
    st = vs.status()
    assert st.has_quorum is True
    assert st.healthy_weight == 6
    assert len(st.healthy_regions) == 3


def test_quorum_lost_on_weight():
    vs = ValidatorSet(required_weight=5, min_regions=1)
    vs.register(Validator("v1", "eu", 2))
    vs.register(Validator("v2", "us", 2))
    assert vs.has_quorum() is False


def test_quorum_requires_min_regions():
    vs = ValidatorSet(required_weight=2, min_regions=2)
    vs.register(Validator("v1", "eu", 5))
    vs.register(Validator("v2", "eu", 5))  # same region
    # weight fine but only 1 region -> no quorum
    assert vs.has_quorum() is False


def test_mark_down_can_break_region_quorum():
    vs = _set()
    vs.mark_down("v1")  # drop eu
    vs.mark_down("v2")  # drop us -> only af region left
    assert vs.has_quorum() is False


def test_assert_quorum_raises_when_lost():
    vs = _set()
    vs.mark_down("v1")
    vs.mark_down("v2")
    with pytest.raises(ValidatorResiliencyError):
        vs.assert_quorum()


def test_mark_up_restores_quorum():
    vs = _set()
    vs.mark_down("v1")
    vs.mark_down("v2")
    assert not vs.has_quorum()
    vs.mark_up("v1")
    assert vs.has_quorum()  # eu + af = 2 regions, weight 4 >= 3


def test_unknown_validator_mark_fails_closed():
    vs = _set()
    with pytest.raises(ValidatorResiliencyError):
        vs.mark_down("ghost")


def test_duplicate_validator_rejected():
    vs = _set()
    with pytest.raises(ValidatorResiliencyError):
        vs.register(Validator("v1", "eu", 1))


def test_validator_validation():
    with pytest.raises(ValidatorResiliencyError):
        Validator("", "eu", 1)
    with pytest.raises(ValidatorResiliencyError):
        Validator("v", "eu", 0)


def test_healthy_by_region_breakdown():
    vs = _set()
    vs.mark_down("v3")
    br = dict(vs.healthy_by_region())
    assert br == {"eu": 2, "us": 2}


def test_set_construction_validation():
    with pytest.raises(ValidatorResiliencyError):
        ValidatorSet(required_weight=0)
    with pytest.raises(ValidatorResiliencyError):
        ValidatorSet(required_weight=1, min_regions=0)


# --------------------------------------------------------------------------- #
# #44 forward-only compensating settlement
# --------------------------------------------------------------------------- #


def _engine_with(entry: SettlementEntry) -> CompensationEngine:
    e = CompensationEngine()
    e.register(entry)
    return e


def test_over_credit_compensated_with_debit():
    orig = SettlementEntry("s1", "acct-1", 100, Direction.CREDIT)
    e = _engine_with(orig)
    # net is +100, target +90 -> need DEBIT 10
    res = e.compensate("s1", target_signed_minor=90, now_epoch=1, reason="fx-adj")
    assert res.required is True
    assert res.entry.direction is Direction.DEBIT
    assert res.entry.amount_minor == 10
    assert res.net_after_minor == 90
    assert res.entry.entry_id == "COMP-s1-1"


def test_under_credit_compensated_with_credit():
    orig = SettlementEntry("s1", "acct-1", 100, Direction.CREDIT)
    e = _engine_with(orig)
    res = e.compensate("s1", 130, 1, "topup")
    assert res.entry.direction is Direction.CREDIT
    assert res.entry.amount_minor == 30
    assert res.net_after_minor == 130


def test_debit_anchor_compensation_direction():
    orig = SettlementEntry("s2", "acct-2", 100, Direction.DEBIT)  # net -100
    e = _engine_with(orig)
    # target -80 -> delta +20 -> CREDIT 20
    res = e.compensate("s2", -80, 1, "refund")
    assert res.entry.direction is Direction.CREDIT
    assert res.entry.amount_minor == 20
    assert res.net_after_minor == -80


def test_no_compensation_when_already_at_target():
    orig = SettlementEntry("s1", "acct-1", 100, Direction.CREDIT)
    e = _engine_with(orig)
    res = e.compensate("s1", 100, 1, "noop")
    assert res.required is False
    assert res.entry is None
    assert res.net_after_minor == 100


def test_repeated_compensation_converges():
    orig = SettlementEntry("s1", "acct-1", 100, Direction.CREDIT)
    e = _engine_with(orig)
    r1 = e.compensate("s1", 90, 1, "adj1")
    assert r1.entry.entry_id == "COMP-s1-1"
    r2 = e.compensate("s1", 95, 2, "adj2")
    assert r2.entry.direction is Direction.CREDIT
    assert r2.entry.amount_minor == 5
    assert r2.entry.entry_id == "COMP-s1-2"
    assert e.net_effect("s1") == 95


def test_original_entry_never_mutated():
    orig = SettlementEntry("s1", "acct-1", 100, Direction.CREDIT)
    e = _engine_with(orig)
    e.compensate("s1", 90, 1, "adj")
    # frozen dataclass — original object unchanged
    assert orig.amount_minor == 100
    assert orig.direction is Direction.CREDIT


def test_unknown_anchor_fails_closed():
    e = CompensationEngine()
    with pytest.raises(CompensatingSettlementError):
        e.compensate("ghost", 1, 1, "x")


def test_duplicate_anchor_rejected():
    orig = SettlementEntry("s1", "acct-1", 100, Direction.CREDIT)
    e = _engine_with(orig)
    with pytest.raises(CompensatingSettlementError):
        e.register(orig)


def test_entry_validation():
    with pytest.raises(CompensatingSettlementError):
        SettlementEntry("s1", "acct-1", 0, Direction.CREDIT)
    with pytest.raises(CompensatingSettlementError):
        SettlementEntry("", "acct-1", 10, Direction.CREDIT)


def test_compensating_entry_to_dict():
    orig = SettlementEntry("s1", "acct-1", 100, Direction.CREDIT)
    e = _engine_with(orig)
    res = e.compensate("s1", 90, 42, "fx-adj")
    d = res.entry.to_dict()
    assert d["anchor_id"] == "s1"
    assert d["direction"] == "DEBIT"
    assert d["amount_minor"] == 10
    assert d["created_at_epoch"] == 42
