"""Tests for the Phase-2 monetary sovereign-core modules.

Covers #20 stablecoin issuance v2, #21 tokenized deposit engine, and
#22 singleness-of-money model.
"""

from __future__ import annotations

import pytest

from korenet_infrastructure.sovereign_crypto_core import (
    IssuanceReceipt,
    MoneyClass,
    RedemptionRule,
    ReservePolicy,
    SettlementLegSpec,
    SinglenessError,
    SinglenessRegistry,
    StablecoinError,
    StablecoinIssuer,
    TokenizedDepositError,
    TokenizedDepositLedger,
)

# --------------------------------------------------------------------------- #
# #20 Stablecoin issuance v2
# --------------------------------------------------------------------------- #


def _issuer(min_bps: int = 10_000) -> StablecoinIssuer:
    return StablecoinIssuer(ReservePolicy(symbol="kUSD", min_reserve_ratio_bps=min_bps))


def test_fully_backed_issue_and_balance():
    iss = _issuer()
    r = iss.issue("alice", 100_00, 100_00)
    assert isinstance(r, IssuanceReceipt)
    assert iss.balance_of("alice") == 100_00
    assert iss.total_supply_minor == 100_00
    assert iss.reserve_ratio_bps() == 10_000


def test_undercollateralized_issue_rejected():
    iss = _issuer(min_bps=10_000)
    with pytest.raises(StablecoinError):
        iss.issue("alice", 100_00, 50_00)  # would be 50% backed


def test_partial_reserve_policy_allows():
    iss = _issuer(min_bps=8_000)  # 80% minimum
    r = iss.issue("alice", 100_00, 80_00)
    assert r.reserve_ratio_bps == 8_000


def test_redeem_reduces_supply_and_balance():
    iss = _issuer()
    iss.issue("alice", 100_00, 100_00)
    iss.redeem("alice", 40_00, 40_00)
    assert iss.balance_of("alice") == 60_00
    assert iss.total_supply_minor == 60_00
    assert iss.reserve_ratio_bps() == 10_000


def test_redeem_over_balance_rejected():
    iss = _issuer()
    iss.issue("alice", 100_00, 100_00)
    with pytest.raises(StablecoinError):
        iss.redeem("alice", 200_00, 0)


def test_frozen_account_cannot_issue_or_redeem():
    iss = _issuer()
    iss.issue("alice", 100_00, 100_00)
    iss.freeze("alice")
    assert iss.is_frozen("alice")
    with pytest.raises(StablecoinError):
        iss.issue("alice", 10_00, 10_00)
    with pytest.raises(StablecoinError):
        iss.redeem("alice", 10_00, 10_00)


def test_seize_requires_freeze_and_burns_supply():
    iss = _issuer()
    iss.issue("alice", 100_00, 100_00)
    with pytest.raises(StablecoinError):
        iss.seize("alice", 10_00)  # not frozen
    iss.freeze("alice")
    iss.seize("alice", 40_00)
    assert iss.balance_of("alice") == 60_00
    assert iss.total_supply_minor == 60_00


def test_circuit_breaker_blocks_ops():
    iss = _issuer()
    iss.trip_breaker("reserve audit")
    assert iss.breaker_tripped
    with pytest.raises(StablecoinError):
        iss.issue("alice", 10_00, 10_00)
    iss.reset_breaker()
    assert not iss.breaker_tripped
    iss.issue("alice", 10_00, 10_00)  # now works


def test_invalid_reserve_policy_rejected():
    with pytest.raises(StablecoinError):
        ReservePolicy(symbol="kUSD", min_reserve_ratio_bps=0)
    with pytest.raises(StablecoinError):
        ReservePolicy(symbol="kUSD", min_reserve_ratio_bps=10_001)


# --------------------------------------------------------------------------- #
# #21 Tokenized deposit engine
# --------------------------------------------------------------------------- #


def test_mint_and_balance():
    led = TokenizedDepositLedger()
    led.mint("bankA", "alice", 500_00, "USD")
    assert led.balance("bankA", "alice", "USD") == 500_00


def test_same_issuer_transfer():
    led = TokenizedDepositLedger()
    led.mint("bankA", "alice", 500_00, "USD")
    led.transfer_same_issuer("bankA", "alice", "bob", 200_00, "USD")
    assert led.balance("bankA", "alice", "USD") == 300_00
    assert led.balance("bankA", "bob", "USD") == 200_00


def test_same_issuer_transfer_insufficient_rejected():
    led = TokenizedDepositLedger()
    led.mint("bankA", "alice", 100_00, "USD")
    with pytest.raises(TokenizedDepositError):
        led.transfer_same_issuer("bankA", "alice", "bob", 200_00, "USD")


def test_tokens_are_issuer_specific():
    led = TokenizedDepositLedger()
    led.mint("bankA", "alice", 100_00, "USD")
    # bankB token balance for alice is independent (zero)
    assert led.balance("bankB", "alice", "USD") == 0


def test_cross_issuer_builds_settlement_legs_not_move():
    led = TokenizedDepositLedger()
    led.mint("bankA", "alice", 500_00, "USD")
    legs = led.build_cross_issuer_settlement(
        "bankA", "alice", "bankB", "bob", 200_00, "USD"
    )
    assert [l.kind for l in legs] == ["BURN", "MINT"]
    assert isinstance(legs[0], SettlementLegSpec)
    # balances unchanged — legs must be executed by a settlement rail
    assert led.balance("bankA", "alice", "USD") == 500_00
    assert led.balance("bankB", "bob", "USD") == 0


def test_cross_issuer_insufficient_rejected():
    led = TokenizedDepositLedger()
    led.mint("bankA", "alice", 100_00, "USD")
    with pytest.raises(TokenizedDepositError):
        led.build_cross_issuer_settlement(
            "bankA", "alice", "bankB", "bob", 200_00, "USD"
        )


def test_cross_issuer_same_issuer_rejected():
    led = TokenizedDepositLedger()
    led.mint("bankA", "alice", 100_00, "USD")
    with pytest.raises(TokenizedDepositError):
        led.build_cross_issuer_settlement(
            "bankA", "alice", "bankA", "bob", 10_00, "USD"
        )


def test_non_positive_amount_rejected():
    led = TokenizedDepositLedger()
    with pytest.raises(TokenizedDepositError):
        led.mint("bankA", "alice", 0, "USD")


# --------------------------------------------------------------------------- #
# #22 Singleness-of-money model
# --------------------------------------------------------------------------- #


def _registry() -> SinglenessRegistry:
    reg = SinglenessRegistry()
    reg.register(
        RedemptionRule(
            money_class=MoneyClass.STABLECOIN,
            currency="USD",
            redeemable_into=MoneyClass.CENTRAL_BANK,
            max_deviation_bps=50,  # 0.5% tolerance
        )
    )
    return reg


def test_at_par_redeems_one_to_one():
    reg = _registry()
    out = reg.redeem_at_par(MoneyClass.STABLECOIN, "USD", 100_00, 10_000)
    assert out == 100_00


def test_within_tolerance_still_redeems():
    reg = _registry()
    v = reg.check_par(MoneyClass.STABLECOIN, "USD", 9_970)  # 0.3% below par
    assert v.within_tolerance
    assert not v.at_par
    assert reg.redeem_at_par(MoneyClass.STABLECOIN, "USD", 100_00, 9_970) == 100_00


def test_depeg_beyond_tolerance_refused():
    reg = _registry()
    v = reg.check_par(MoneyClass.STABLECOIN, "USD", 9_000)  # 10% below par
    assert not v.within_tolerance
    assert v.deviation_bps == 1_000
    with pytest.raises(SinglenessError):
        reg.redeem_at_par(MoneyClass.STABLECOIN, "USD", 100_00, 9_000)


def test_unregistered_class_fails_closed():
    reg = _registry()
    with pytest.raises(SinglenessError):
        reg.check_par(MoneyClass.EMONEY, "USD", 10_000)


def test_duplicate_rule_rejected():
    reg = _registry()
    with pytest.raises(SinglenessError):
        reg.register(
            RedemptionRule(
                money_class=MoneyClass.STABLECOIN,
                currency="USD",
                redeemable_into=MoneyClass.CENTRAL_BANK,
                max_deviation_bps=10,
            )
        )


def test_self_redemption_rule_rejected():
    with pytest.raises(SinglenessError):
        RedemptionRule(
            money_class=MoneyClass.CENTRAL_BANK,
            currency="USD",
            redeemable_into=MoneyClass.CENTRAL_BANK,
            max_deviation_bps=0,
        )


def test_non_positive_ratio_rejected():
    reg = _registry()
    with pytest.raises(SinglenessError):
        reg.check_par(MoneyClass.STABLECOIN, "USD", 0)
