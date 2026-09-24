"""Tests for the final Phase-2 sovereign-core modules.

Covers #18 BTC covenant policy, #19 Lightning / channel factory, and
#23 monetary policy sculpting.
"""

from __future__ import annotations

import pytest

from korenet_infrastructure.sovereign_crypto_core import (
    ActionType,
    ChannelFactory,
    ChannelParams,
    ChannelState,
    CovenantError,
    CovenantPolicy,
    CovenantTemplate,
    LightningError,
    MonetaryPolicyEngine,
    MonetaryPolicyError,
    PaymentChannel,
    PolicyBounds,
    PolicyProposal,
    SpendProposal,
)

# --------------------------------------------------------------------------- #
# #18 BTC covenant policy
# --------------------------------------------------------------------------- #


def test_vault_delay_blocks_early_spend():
    pol = CovenantPolicy()
    pol.register(
        CovenantTemplate(
            covenant_id="vault1",
            created_at_epoch=1000,
            unvault_delay_seconds=600,
            address_allowlist=frozenset({"recovery"}),
        )
    )
    early = SpendProposal("recovery", 10_000, requested_at_epoch=1100, confirmations=6)
    d = pol.evaluate("vault1", early, now_epoch=1100)
    assert not d.allowed
    assert any("unvault delay" in r for r in d.reasons)


def test_vault_allows_after_delay_to_allowlisted():
    pol = CovenantPolicy()
    pol.register(
        CovenantTemplate(
            covenant_id="vault1",
            created_at_epoch=1000,
            unvault_delay_seconds=600,
            address_allowlist=frozenset({"recovery"}),
        )
    )
    ok = SpendProposal("recovery", 10_000, requested_at_epoch=1700, confirmations=6)
    d = pol.evaluate("vault1", ok, now_epoch=1700)
    assert d.allowed


def test_allowlist_rejects_unknown_destination():
    pol = CovenantPolicy()
    pol.register(
        CovenantTemplate(
            covenant_id="al",
            created_at_epoch=0,
            address_allowlist=frozenset({"a", "b"}),
        )
    )
    d = pol.evaluate(
        "al", SpendProposal("z", 1, requested_at_epoch=1, confirmations=1), now_epoch=1
    )
    assert not d.allowed
    assert any("allowlist" in r for r in d.reasons)


def test_value_cap_enforced():
    pol = CovenantPolicy()
    pol.register(
        CovenantTemplate(covenant_id="cap", created_at_epoch=0, value_cap_sat=5_000)
    )
    over = SpendProposal("x", 6_000, requested_at_epoch=1, confirmations=1)
    under = SpendProposal("x", 4_000, requested_at_epoch=1, confirmations=1)
    assert not pol.evaluate("cap", over, now_epoch=1).allowed
    assert pol.evaluate("cap", under, now_epoch=1).allowed


def test_min_confirmations_enforced():
    pol = CovenantPolicy()
    pol.register(
        CovenantTemplate(covenant_id="c", created_at_epoch=0, min_confirmations=3)
    )
    d = pol.evaluate(
        "c", SpendProposal("x", 1, requested_at_epoch=1, confirmations=1), now_epoch=1
    )
    assert not d.allowed


def test_unknown_covenant_fails_closed():
    pol = CovenantPolicy()
    d = pol.evaluate(
        "ghost",
        SpendProposal("x", 1, requested_at_epoch=1, confirmations=1),
        now_epoch=1,
    )
    assert not d.allowed
    assert any("unknown covenant" in r for r in d.reasons)


def test_constraintless_covenant_rejected():
    with pytest.raises(CovenantError):
        CovenantTemplate(covenant_id="empty", created_at_epoch=0)


def test_duplicate_covenant_registration_rejected():
    pol = CovenantPolicy()
    t = CovenantTemplate(covenant_id="c", created_at_epoch=0, value_cap_sat=1)
    pol.register(t)
    with pytest.raises(CovenantError):
        pol.register(t)


def test_multiple_constraints_all_must_pass():
    pol = CovenantPolicy()
    pol.register(
        CovenantTemplate(
            covenant_id="multi",
            created_at_epoch=0,
            address_allowlist=frozenset({"ok"}),
            value_cap_sat=5_000,
            min_confirmations=2,
        )
    )
    # good destination + amount, but too few confirmations -> denied
    d = pol.evaluate(
        "multi",
        SpendProposal("ok", 4_000, requested_at_epoch=10, confirmations=1),
        now_epoch=10,
    )
    assert not d.allowed


# --------------------------------------------------------------------------- #
# #19 Lightning / channel factory
# --------------------------------------------------------------------------- #


def _channel(cap=1_000_000, reserve=0) -> PaymentChannel:
    return PaymentChannel(ChannelParams("ch1", capacity_sat=cap, reserve_sat=reserve))


def test_open_requires_balance_sum_equals_capacity():
    ch = _channel(cap=1_000_000)
    with pytest.raises(LightningError):
        ch.open(600_000, 300_000)  # sums to 900k != 1m
    ch.open(600_000, 400_000)
    assert ch.state == ChannelState.OPEN


def test_pay_and_receive_conserve_balance():
    ch = _channel(cap=1_000_000)
    ch.open(600_000, 400_000)
    ch.pay(100_000)
    assert ch.local_balance == 500_000
    assert ch.remote_balance == 500_000
    ch.receive(50_000)
    assert ch.local_balance == 550_000
    assert ch.remote_balance == 450_000
    assert ch.commitment_number == 2


def test_pay_respects_reserve():
    ch = _channel(cap=1_000_000, reserve=100_000)
    ch.open(500_000, 500_000)
    with pytest.raises(LightningError):
        ch.pay(450_000)  # would leave 50k < reserve 100k
    ch.pay(400_000)  # leaves exactly 100k == reserve, allowed
    assert ch.local_balance == 100_000


def test_cannot_pay_on_unopened_channel():
    ch = _channel()
    with pytest.raises(LightningError):
        ch.pay(1)


def test_can_route_reflects_capacity():
    ch = _channel(cap=1_000_000, reserve=50_000)
    ch.open(300_000, 700_000)
    assert ch.can_route(200_000)
    assert not ch.can_route(300_000)  # would breach reserve


def test_close_returns_final_split():
    ch = _channel(cap=1_000_000)
    ch.open(600_000, 400_000)
    ch.pay(100_000)
    split = ch.close()
    assert split == (500_000, 500_000)
    assert ch.state == ChannelState.CLOSED


def test_factory_conserves_funding():
    factory = ChannelFactory()
    allocs = [
        (ChannelParams("a", 400_000), 400_000, 0),
        (ChannelParams("b", 500_000), 250_000, 250_000),
    ]
    channels = factory.open_batch(1_000_000, allocs)
    assert len(channels) == 2
    assert all(c.state == ChannelState.OPEN for c in channels)


def test_factory_rejects_overspend():
    factory = ChannelFactory()
    allocs = [
        (ChannelParams("a", 700_000), 700_000, 0),
        (ChannelParams("b", 700_000), 700_000, 0),
    ]
    with pytest.raises(LightningError):
        factory.open_batch(1_000_000, allocs)


def test_factory_rejects_duplicate_channel_id():
    factory = ChannelFactory()
    allocs = [
        (ChannelParams("dup", 100_000), 100_000, 0),
        (ChannelParams("dup", 100_000), 100_000, 0),
    ]
    with pytest.raises(LightningError):
        factory.open_batch(1_000_000, allocs)


def test_reserve_cannot_exceed_half_capacity():
    with pytest.raises(LightningError):
        ChannelParams("x", capacity_sat=100_000, reserve_sat=60_000)


# --------------------------------------------------------------------------- #
# #23 Monetary policy sculpting
# --------------------------------------------------------------------------- #


def _engine() -> MonetaryPolicyEngine:
    return MonetaryPolicyEngine(
        PolicyBounds(
            min_supply=0,
            max_supply=1_000_000,
            max_single_action_delta=200_000,
            quorum_required=2,
        ),
        initial_buckets={"reserve": 300_000, "circulation": 200_000},
    )


def test_initial_supply():
    eng = _engine()
    assert eng.total_supply == 500_000


def test_expand_within_bounds():
    eng = _engine()
    r = eng.execute(
        PolicyProposal(
            "p1", ActionType.EXPAND, 100_000, "circulation", frozenset({"a", "b"})
        )
    )
    assert eng.total_supply == 600_000
    assert r.bucket_balances["circulation"] == 300_000


def test_expand_beyond_max_supply_rejected():
    eng = _engine()
    with pytest.raises(MonetaryPolicyError):
        # supply 500k + 200k(max delta) would be 700k which is fine; instead
        # trip max_supply by first expanding then trying to exceed cap.
        eng.execute(
            PolicyProposal(
                "p1", ActionType.EXPAND, 200_000, "reserve", frozenset({"a", "b"})
            )
        )
        eng.execute(
            PolicyProposal(
                "p2", ActionType.EXPAND, 200_000, "reserve", frozenset({"a", "b"})
            )
        )
        eng.execute(
            PolicyProposal(
                "p3", ActionType.EXPAND, 200_000, "reserve", frozenset({"a", "b"})
            )
        )


def test_quorum_not_met_rejected():
    eng = _engine()
    with pytest.raises(MonetaryPolicyError):
        eng.execute(
            PolicyProposal("p1", ActionType.EXPAND, 10_000, "reserve", frozenset({"a"}))
        )


def test_single_action_delta_cap_enforced():
    eng = _engine()
    with pytest.raises(MonetaryPolicyError):
        eng.execute(
            PolicyProposal(
                "p1", ActionType.EXPAND, 300_000, "reserve", frozenset({"a", "b"})
            )
        )


def test_contract_reduces_supply():
    eng = _engine()
    eng.execute(
        PolicyProposal(
            "p1", ActionType.CONTRACT, 100_000, "reserve", frozenset({"a", "b"})
        )
    )
    assert eng.total_supply == 400_000
    assert eng.bucket_balance("reserve") == 200_000


def test_contract_below_bucket_rejected():
    eng = _engine()
    # circulation holds 200k; contracting exactly 200k is valid, but contracting
    # from a bucket that lacks the balance must fail closed.
    with pytest.raises(MonetaryPolicyError):
        eng.execute(
            PolicyProposal(
                "p1", ActionType.CONTRACT, 150_000, "nonexistent", frozenset({"a", "b"})
            )
        )


def test_rebalance_conserves_total():
    eng = _engine()
    eng.execute(
        PolicyProposal(
            "p1",
            ActionType.REBALANCE,
            100_000,
            "reserve",
            frozenset({"a", "b"}),
            to_bucket="circulation",
        )
    )
    assert eng.total_supply == 500_000  # unchanged
    assert eng.bucket_balance("reserve") == 200_000
    assert eng.bucket_balance("circulation") == 300_000


def test_rebalance_requires_to_bucket():
    with pytest.raises(MonetaryPolicyError):
        PolicyProposal(
            "p1", ActionType.REBALANCE, 10_000, "reserve", frozenset({"a", "b"})
        )


def test_duplicate_proposal_rejected():
    eng = _engine()
    p = PolicyProposal(
        "p1", ActionType.EXPAND, 10_000, "reserve", frozenset({"a", "b"})
    )
    eng.execute(p)
    with pytest.raises(MonetaryPolicyError):
        eng.execute(p)


def test_initial_supply_outside_bounds_rejected():
    with pytest.raises(MonetaryPolicyError):
        MonetaryPolicyEngine(
            PolicyBounds(
                min_supply=0,
                max_supply=100,
                max_single_action_delta=10,
                quorum_required=1,
            ),
            initial_buckets={"reserve": 1_000},
        )
