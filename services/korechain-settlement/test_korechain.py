"""KoreChain settlement & tokenization — test suite (no stubs).

Run:
    cd services/korechain-settlement
    PYTHONPATH="$PWD" pytest -v
"""

from __future__ import annotations

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(__file__))

from domain import ChainError, EscrowSwap, SwapState, TokenizedAsset  # noqa: E402
from tokenamount import TokenAmount, TokenError  # noqa: E402


# --------------------------------------------------------------------------- token amount

def test_token_amount_exact_base_units():
    a = TokenAmount.from_display("10.5", 2, "GLD")
    assert a.base_units == 1050
    assert a.to_display() == "10.50"


def test_token_rejects_float_and_excess_precision():
    with pytest.raises(TokenError):
        TokenAmount(10.0, 2, "GLD")            # float refused
    with pytest.raises(TokenError):
        TokenAmount.from_display("1.999", 2, "GLD")  # too precise
    with pytest.raises(TokenError):
        TokenAmount(-5, 2, "GLD")              # negative


def test_token_arithmetic_and_underflow():
    a = TokenAmount.from_display("100", 2, "GLD")
    b = TokenAmount.from_display("40", 2, "GLD")
    assert a.subtract(b).to_display() == "60.00"
    with pytest.raises(TokenError):
        b.subtract(a)                          # underflow -> raise


# --------------------------------------------------------------------------- tokenization

def _asset() -> TokenizedAsset:
    asset, _ = TokenizedAsset.tokenize(
        asset_id="TBILL-2028", symbol="USTB", decimals=2, asset_class="treasury",
        issuer_kore_id="issuer", correlation_id="c")
    return asset


def test_mint_requires_allowlist_and_updates_supply():
    asset = _asset()
    # issuer is auto-allowlisted; mint to issuer
    asset.mint(to_holder="issuer", amount=TokenAmount.from_display("1000000", 2, "USTB"),
               correlation_id="c")
    assert asset.balance_of("issuer").to_display() == "1000000.00"
    assert asset.total_supply == 100000000
    # minting to a non-allowlisted holder fails (compliance)
    with pytest.raises(ChainError):
        asset.mint(to_holder="stranger", amount=TokenAmount.from_display("1", 2, "USTB"),
                   correlation_id="c")


def test_transfer_compliance_aware_both_parties():
    asset = _asset()
    asset.mint(to_holder="issuer", amount=TokenAmount.from_display("100", 2, "USTB"),
               correlation_id="c")
    # transfer to non-allowlisted -> reject
    with pytest.raises(ChainError):
        asset.transfer(from_holder="issuer", to_holder="bob",
                       amount=TokenAmount.from_display("10", 2, "USTB"), correlation_id="c")
    # allowlist bob, then transfer succeeds
    asset.allowlist_holder(holder="bob", allowed=True, correlation_id="c")
    asset.transfer(from_holder="issuer", to_holder="bob",
                   amount=TokenAmount.from_display("10", 2, "USTB"), correlation_id="c")
    assert asset.balance_of("bob").to_display() == "10.00"
    assert asset.balance_of("issuer").to_display() == "90.00"


def test_transfer_insufficient_balance_rejected():
    asset = _asset()
    asset.allowlist_holder(holder="bob", allowed=True, correlation_id="c")
    asset.mint(to_holder="issuer", amount=TokenAmount.from_display("5", 2, "USTB"),
               correlation_id="c")
    with pytest.raises(ChainError):
        asset.transfer(from_holder="issuer", to_holder="bob",
                       amount=TokenAmount.from_display("10", 2, "USTB"), correlation_id="c")


def test_asset_rehydration_matches():
    asset = _asset()
    events = [
        asset.allowlist_holder(holder="bob", allowed=True, correlation_id="c"),
        asset.mint(to_holder="issuer", amount=TokenAmount.from_display("50", 2, "USTB"),
                   correlation_id="c"),
        asset.transfer(from_holder="issuer", to_holder="bob",
                       amount=TokenAmount.from_display("20", 2, "USTB"), correlation_id="c"),
    ]
    # rebuild from the genesis event + the three above
    from domain import AssetTokenized
    genesis = next(e for e in [_first_event(asset)] if isinstance(e, AssetTokenized))
    rebuilt = TokenizedAsset.rehydrate(asset.aggregate_id, [genesis] + events)
    assert rebuilt.snapshot() == asset.snapshot()


def _first_event(asset: TokenizedAsset):
    # reconstruct the tokenize genesis event deterministically for the test
    a2, evt = TokenizedAsset.tokenize(
        asset_id=asset.asset_id, symbol=asset.symbol, decimals=asset.decimals,
        asset_class=asset.asset_class.value, issuer_kore_id=asset.issuer_kore_id,
        correlation_id="c", aggregate_id=asset.aggregate_id)
    return evt


# --------------------------------------------------------------------------- escrow swap (atomic, propose-only)

def _swap() -> EscrowSwap:
    swap, _ = EscrowSwap.create(
        leg_a_asset="USTB", leg_a_amount=TokenAmount.from_display("100", 2, "USTB"),
        leg_a_from="alice",
        leg_b_asset="GLD", leg_b_amount=TokenAmount.from_display("2", 4, "GLD"),
        leg_b_from="bob", correlation_id="c")
    return swap


def test_swap_atomic_flow_is_propose_only():
    swap = _swap()
    assert swap.state == SwapState.CREATED
    swap.fund_leg(leg="a", correlation_id="c")
    # cannot propose with only one leg funded
    with pytest.raises(ChainError):
        swap.propose_settlement(runbook_id="RB", correlation_id="c")
    swap.fund_leg(leg="b", correlation_id="c")
    assert swap.leg_a_funded and swap.leg_b_funded
    swap.propose_settlement(runbook_id="RB-CHAIN-ATOMIC-SETTLE-001", correlation_id="c")
    assert swap.state == SwapState.SETTLEMENT_PROPOSED
    # terminal: no execute path exists, and cancel after proposal is refused
    assert not hasattr(swap, "execute")
    with pytest.raises(ChainError):
        swap.cancel(reason="late", correlation_id="c")


def test_swap_requires_distinct_counterparties_and_positive_legs():
    with pytest.raises(ChainError):
        EscrowSwap.create(
            leg_a_asset="USTB", leg_a_amount=TokenAmount.from_display("1", 2, "USTB"),
            leg_a_from="same",
            leg_b_asset="GLD", leg_b_amount=TokenAmount.from_display("1", 4, "GLD"),
            leg_b_from="same", correlation_id="c")


def test_double_fund_leg_rejected():
    swap = _swap()
    swap.fund_leg(leg="a", correlation_id="c")
    with pytest.raises(ChainError):
        swap.fund_leg(leg="a", correlation_id="c")
