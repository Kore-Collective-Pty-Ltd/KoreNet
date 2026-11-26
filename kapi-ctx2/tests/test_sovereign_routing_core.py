"""Tests for Phase-3 Wave 11 — routing / liquidity cluster.

Covers:
  * #24 liquidity-aware routing + #13 MEV-aware routing (liquidity_router)
  * #14 sequencer / relay failover (sequencer_fallback)
  * #26 intraday liquidity optimizer (intraday_optimizer)
"""

from __future__ import annotations

import pytest

from korenet_infrastructure.sovereign_crypto_core import (
    CashflowBucket,
    DiscretionaryOutflow,
    IntradayLiquidityOptimizer,
    IntradayOptimizerError,
    LiquidityRouter,
    LiquidityRouterError,
    RouteVenue,
    Sequencer,
    SequencerFailover,
    SequencerFailoverError,
)

# --------------------------------------------------------------------------- #
# #24 / #13 liquidity + MEV aware routing
# --------------------------------------------------------------------------- #


def _router() -> LiquidityRouter:
    r = LiquidityRouter()
    r.register_venue(RouteVenue("venueA", "USDC", 1_000_000, fee_bps=5, mev_bps=2))
    r.register_venue(RouteVenue("venueB", "USDC", 1_000_000, fee_bps=3, mev_bps=8))
    r.register_venue(RouteVenue("venueC", "USDC", 100, fee_bps=1, mev_bps=1))
    return r


def test_route_picks_lowest_effective_cost():
    r = _router()
    d = r.route("USDC", 500_000)
    # venueC cheapest by bps but lacks liquidity; A eff=7 vs B eff=11.
    assert d.venue_id == "venueA"
    assert d.effective_bps == 7
    # 500_000 * 7 / 10_000 = 350
    assert d.estimated_cost_minor == 350


def test_route_skips_illiquid_venue():
    r = _router()
    d = r.route("USDC", 200)  # venueC (100) too small
    assert d.venue_id == "venueA"


def test_route_mev_tolerance_filters():
    r = _router()
    # cap MEV at 2 bps -> venueB (8) excluded, venueC illiquid at this size.
    d = r.route("USDC", 500_000, max_mev_bps=2)
    assert d.venue_id == "venueA"


def test_route_all_exceed_mev_fails_closed():
    r = LiquidityRouter()
    r.register_venue(RouteVenue("x", "ETH", 10, fee_bps=1, mev_bps=50))
    with pytest.raises(LiquidityRouterError):
        r.route("ETH", 5, max_mev_bps=10)


def test_route_no_liquidity_fails_closed():
    r = _router()
    with pytest.raises(LiquidityRouterError):
        r.route("USDC", 2_000_000)


def test_route_unknown_asset_fails_closed():
    r = _router()
    with pytest.raises(LiquidityRouterError):
        r.route("DAI", 1)


def test_route_nonpositive_amount_rejected():
    r = _router()
    with pytest.raises(LiquidityRouterError):
        r.route("USDC", 0)


def test_duplicate_venue_rejected():
    r = _router()
    with pytest.raises(LiquidityRouterError):
        r.register_venue(RouteVenue("venueA", "USDC", 1, 1, 1))


def test_negative_liquidity_rejected():
    with pytest.raises(LiquidityRouterError):
        RouteVenue("v", "USDC", -1, 1, 1)


def test_update_liquidity_changes_routing():
    r = _router()
    r.update_liquidity("USDC", "venueC", 10_000_000)
    d = r.route("USDC", 500_000)
    # venueC now liquid and cheapest (eff=2).
    assert d.venue_id == "venueC"
    assert d.effective_bps == 2


def test_update_liquidity_unknown_fails_closed():
    r = _router()
    with pytest.raises(LiquidityRouterError):
        r.update_liquidity("USDC", "nope", 1)


def test_route_tie_break_by_venue_id():
    r = LiquidityRouter()
    r.register_venue(RouteVenue("zeta", "USDC", 100, fee_bps=2, mev_bps=1))
    r.register_venue(RouteVenue("alpha", "USDC", 100, fee_bps=1, mev_bps=2))
    d = r.route("USDC", 10)  # both eff=3
    assert d.venue_id == "alpha"


# --------------------------------------------------------------------------- #
# #14 sequencer failover
# --------------------------------------------------------------------------- #


def _failover() -> SequencerFailover:
    f = SequencerFailover()
    f.register(Sequencer("seq1", "op", priority=10, endpoint="https://s1"))
    f.register(Sequencer("seq2", "op", priority=5, endpoint="https://s2"))
    f.register(Sequencer("seq3", "op", priority=1, endpoint="https://s3"))
    return f


def test_select_highest_priority_healthy():
    f = _failover()
    assert f.select("op").sequencer_id == "seq1"


def test_select_falls_back_when_primary_down():
    f = _failover()
    f.mark_down("op", "seq1")
    assert f.select("op").sequencer_id == "seq2"


def test_select_second_fallback():
    f = _failover()
    f.mark_down("op", "seq1")
    f.mark_down("op", "seq2")
    assert f.select("op").sequencer_id == "seq3"


def test_all_down_fails_closed():
    f = _failover()
    for s in ("seq1", "seq2", "seq3"):
        f.mark_down("op", s)
    with pytest.raises(SequencerFailoverError):
        f.select("op")


def test_mark_up_restores():
    f = _failover()
    f.mark_down("op", "seq1")
    assert f.select("op").sequencer_id == "seq2"
    f.mark_up("op", "seq1")
    assert f.select("op").sequencer_id == "seq1"


def test_unknown_chain_fails_closed():
    f = _failover()
    with pytest.raises(SequencerFailoverError):
        f.select("arbitrum")


def test_mark_unknown_sequencer_fails_closed():
    f = _failover()
    with pytest.raises(SequencerFailoverError):
        f.mark_down("op", "ghost")


def test_duplicate_sequencer_rejected():
    f = _failover()
    with pytest.raises(SequencerFailoverError):
        f.register(Sequencer("seq1", "op", priority=99, endpoint="https://dup"))


def test_is_healthy_reflects_marks():
    f = _failover()
    assert f.is_healthy("op", "seq1") is True
    f.mark_down("op", "seq1")
    assert f.is_healthy("op", "seq1") is False


def test_select_tie_break_by_id():
    f = SequencerFailover()
    f.register(Sequencer("bbb", "op", priority=7, endpoint="https://b"))
    f.register(Sequencer("aaa", "op", priority=7, endpoint="https://a"))
    assert f.select("op").sequencer_id == "aaa"


# --------------------------------------------------------------------------- #
# #26 intraday liquidity optimizer
# --------------------------------------------------------------------------- #


def test_optimize_places_outflows_within_headroom():
    opt = IntradayLiquidityOptimizer(opening_balance_minor=1_000, floor_minor=0)
    buckets = [
        CashflowBucket(0, 200),  # bal 1200
        CashflowBucket(1, -100),  # bal 1100
        CashflowBucket(2, 300),  # bal 1400
    ]
    outflows = [DiscretionaryOutflow("o1", 800, earliest_slot=0, latest_slot=2)]
    sched = opt.optimize(buckets, outflows)
    # earliest feasible: at slot 0, tail_min = min(1200,1100,1400)=1100; 1100-800=300>=0 OK
    assert sched.placements["o1"] == 0
    assert sched.min_projected_minor >= 0


def test_optimize_defers_to_later_slot_when_early_infeasible():
    opt = IntradayLiquidityOptimizer(opening_balance_minor=100, floor_minor=0)
    buckets = [
        CashflowBucket(0, 0),  # bal 100
        CashflowBucket(1, 900),  # bal 1000
    ]
    outflows = [DiscretionaryOutflow("o1", 500, earliest_slot=0, latest_slot=1)]
    sched = opt.optimize(buckets, outflows)
    # slot0 tail_min=min(100,1000)=100; 100-500<0 -> defer. slot1 tail_min=1000 ok.
    assert sched.placements["o1"] == 1


def test_optimize_infeasible_outflow_fails_closed():
    opt = IntradayLiquidityOptimizer(opening_balance_minor=100, floor_minor=0)
    buckets = [CashflowBucket(0, 0)]
    outflows = [DiscretionaryOutflow("o1", 500, earliest_slot=0, latest_slot=0)]
    with pytest.raises(IntradayOptimizerError):
        opt.optimize(buckets, outflows)


def test_committed_curve_breach_fails_closed():
    opt = IntradayLiquidityOptimizer(opening_balance_minor=100, floor_minor=50)
    buckets = [CashflowBucket(0, -80)]  # bal 20 < floor 50
    with pytest.raises(IntradayOptimizerError):
        opt.optimize(buckets, [])


def test_opening_below_floor_fails_closed():
    opt = IntradayLiquidityOptimizer(opening_balance_minor=10, floor_minor=50)
    with pytest.raises(IntradayOptimizerError):
        opt.optimize([CashflowBucket(0, 100)], [])


def test_optimize_respects_floor_across_multiple_outflows():
    opt = IntradayLiquidityOptimizer(opening_balance_minor=1_000, floor_minor=100)
    buckets = [CashflowBucket(0, 0), CashflowBucket(1, 0), CashflowBucket(2, 0)]
    outflows = [
        DiscretionaryOutflow("a", 400, 0, 2),
        DiscretionaryOutflow("b", 400, 0, 2),
    ]
    sched = opt.optimize(buckets, outflows)
    # 1000 - 400 - 400 = 200 >= floor 100
    assert sched.min_projected_minor >= 100
    assert sched.projected_close_minor == 200


def test_optimize_third_outflow_infeasible_fails_closed():
    opt = IntradayLiquidityOptimizer(opening_balance_minor=1_000, floor_minor=100)
    buckets = [CashflowBucket(0, 0)]
    outflows = [
        DiscretionaryOutflow("a", 400, 0, 0),
        DiscretionaryOutflow("b", 400, 0, 0),
        DiscretionaryOutflow("c", 200, 0, 0),  # 1000-400-400-200=0 < floor 100
    ]
    with pytest.raises(IntradayOptimizerError):
        opt.optimize(buckets, outflows)


def test_empty_inputs_fail_closed():
    opt = IntradayLiquidityOptimizer(opening_balance_minor=1_000, floor_minor=0)
    with pytest.raises(IntradayOptimizerError):
        opt.optimize([], [])


def test_duplicate_bucket_rejected():
    opt = IntradayLiquidityOptimizer(opening_balance_minor=1_000, floor_minor=0)
    with pytest.raises(IntradayOptimizerError):
        opt.optimize([CashflowBucket(0, 1), CashflowBucket(0, 2)], [])


def test_outflow_validation():
    with pytest.raises(IntradayOptimizerError):
        DiscretionaryOutflow("x", 0, 0, 1)
    with pytest.raises(IntradayOptimizerError):
        DiscretionaryOutflow("x", 10, 3, 1)


def test_schedule_to_dict_round_trips():
    opt = IntradayLiquidityOptimizer(opening_balance_minor=500, floor_minor=0)
    sched = opt.optimize(
        [CashflowBucket(0, 0)],
        [DiscretionaryOutflow("o1", 100, 0, 0)],
    )
    d = sched.to_dict()
    assert d["placements"] == {"o1": 0}
    assert d["projected_close_minor"] == 400
