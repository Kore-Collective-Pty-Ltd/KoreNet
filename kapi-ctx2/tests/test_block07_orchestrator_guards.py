"""Tests for the fail-closed guards in the Block 07 sovereign genesis orchestrator.

These cover the validation added around the M1 burn quantity, token scale, receipt
status and anchor window. Each guard exists to stop genesis proceeding on an
assumption, so the property under test is always that it RAISES rather than
defaulting.

No key material is used: the guards depend only on `_env`, `_m1_address` and `_rpc`,
so instances are built with `object.__new__` instead of running `__init__` (which
fail-closes on LICK_HMAC_KEY / KORECHAIN_DEPLOYER_KEY by design).
"""

from __future__ import annotations

from decimal import Decimal, localcontext

import pytest

from korenet_infrastructure.genesis.block07_sovereign_genesis_orchestrator import (
    SOVEREIGN_ANCHOR_BLOCK,
    SOVEREIGN_ANCHOR_WINDOW_END,
    Block07GenesisError,
    Block07SovereignGenesisOrchestrator,
)

M1 = "0x" + "1" * 40


def orch(env=None, m1_address=None, rpc=None):
    """Bare instance exposing only the state the guards actually read."""
    o = object.__new__(Block07SovereignGenesisOrchestrator)
    o._env = dict(env or {})
    o._m1_address = m1_address
    if rpc is not None:
        o._rpc = rpc
    return o


# ── Burn quantity resolution ─────────────────────────────────────────────────


def test_no_m1_contract_and_no_quantity_resolves_to_nothing():
    assert orch()._resolve_burn_config() == (None, None)


def test_m1_contract_without_quantity_fails_closed():
    # An unspecified monetary quantity is an unresolved input, never a default.
    with pytest.raises(Block07GenesisError, match="no burn quantity was configured"):
        orch(m1_address=M1)._resolve_burn_config()


def test_retired_burn_amount_variable_is_rejected():
    # BLOCK07_M1_BURN_AMOUNT meant 18-decimal wei against a 6-decimal token.
    with pytest.raises(Block07GenesisError, match="retired"):
        orch({"BLOCK07_M1_BURN_AMOUNT": "7000000000000000000"})._resolve_burn_config()


def test_retired_variable_is_rejected_even_alongside_a_valid_quantity():
    env = {"BLOCK07_M1_BURN_AMOUNT": "7", "BLOCK07_M1_BURN_TOKENS": "7"}
    with pytest.raises(Block07GenesisError, match="retired"):
        orch(env, m1_address=M1)._resolve_burn_config()


def test_both_quantity_forms_together_are_ambiguous_and_rejected():
    env = {"BLOCK07_M1_BURN_TOKENS": "7", "BLOCK07_M1_BURN_BASE_UNITS": "7000000"}
    with pytest.raises(Block07GenesisError, match="mutually exclusive"):
        orch(env, m1_address=M1)._resolve_burn_config()


def test_tokens_form_returns_decimal_and_defers_scaling():
    tokens, base = orch(
        {"BLOCK07_M1_BURN_TOKENS": "7"}, m1_address=M1
    )._resolve_burn_config()
    assert tokens == Decimal("7")
    assert base is None


def test_tokens_form_preserves_fractional_precision():
    tokens, _ = orch(
        {"BLOCK07_M1_BURN_TOKENS": "7.000001"}, m1_address=M1
    )._resolve_burn_config()
    assert tokens == Decimal("7.000001")


def test_base_units_form_is_used_verbatim():
    tokens, base = orch(
        {"BLOCK07_M1_BURN_BASE_UNITS": "7000000"}, m1_address=M1
    )._resolve_burn_config()
    assert tokens is None
    assert base == 7000000


@pytest.mark.parametrize("raw", ["0", "-1", "-0.5"])
def test_non_positive_token_quantity_is_rejected(raw):
    with pytest.raises(Block07GenesisError, match="must be positive"):
        orch({"BLOCK07_M1_BURN_TOKENS": raw}, m1_address=M1)._resolve_burn_config()


@pytest.mark.parametrize("raw", ["0", "-1"])
def test_non_positive_base_units_are_rejected(raw):
    with pytest.raises(Block07GenesisError, match="must be positive"):
        orch({"BLOCK07_M1_BURN_BASE_UNITS": raw}, m1_address=M1)._resolve_burn_config()


def test_unparseable_token_quantity_is_rejected():
    with pytest.raises(Block07GenesisError, match="not a decimal"):
        orch({"BLOCK07_M1_BURN_TOKENS": "seven"}, m1_address=M1)._resolve_burn_config()


@pytest.mark.parametrize("raw", ["seven", "7.5", "0x7"])
def test_unparseable_base_units_are_rejected(raw):
    with pytest.raises(Block07GenesisError, match="not an integer"):
        orch({"BLOCK07_M1_BURN_BASE_UNITS": raw}, m1_address=M1)._resolve_burn_config()


def test_whitespace_only_quantity_is_treated_as_absent():
    with pytest.raises(Block07GenesisError, match="no burn quantity was configured"):
        orch({"BLOCK07_M1_BURN_TOKENS": "   "}, m1_address=M1)._resolve_burn_config()


# ── Token scale ──────────────────────────────────────────────────────────────


def test_decimals_are_read_from_the_contract_not_assumed():
    calls = []

    def rpc(method, params):
        calls.append((method, params))
        return "0x6"

    assert orch(rpc=rpc)._get_token_decimals(M1) == 6
    assert calls[0][0] == "eth_call"
    assert calls[0][1][0]["to"] == M1


@pytest.mark.parametrize("empty", ["0x", "", None, 6])
def test_empty_decimals_response_refuses_to_guess_scale(empty):
    with pytest.raises(Block07GenesisError, match="refusing to guess scale"):
        orch(rpc=lambda *_: empty)._get_token_decimals(M1)


def test_implausible_decimals_are_rejected():
    with pytest.raises(Block07GenesisError, match="implausible"):
        orch(rpc=lambda *_: hex(37))._get_token_decimals(M1)


def test_decimals_boundary_of_36_is_accepted():
    assert orch(rpc=lambda *_: hex(36))._get_token_decimals(M1) == 36


def test_zero_decimals_is_accepted():
    assert orch(rpc=lambda *_: "0x0")._get_token_decimals(M1) == 0


# ── Receipt status ───────────────────────────────────────────────────────────


def test_successful_receipt_is_accepted():
    assert (
        Block07SovereignGenesisOrchestrator._require_success({"status": "0x1"}, "SARB")
        == "0x1"
    )


def test_uppercase_success_status_is_accepted():
    assert (
        Block07SovereignGenesisOrchestrator._require_success({"status": "0X1"}, "SARB")
        == "0x1"
    )


@pytest.mark.parametrize("status", ["0x0", None, "", "1", 1, "0x2"])
def test_a_mined_but_unsuccessful_transaction_fails_closed(status):
    # Being mined is not being successful; a revert must never pass as settlement.
    with pytest.raises(Block07GenesisError, match="did not succeed on chain"):
        Block07SovereignGenesisOrchestrator._require_success(
            {"status": status}, "M1 burn"
        )


def test_receipt_without_status_field_fails_closed():
    with pytest.raises(Block07GenesisError, match="did not succeed on chain"):
        Block07SovereignGenesisOrchestrator._require_success({}, "Investec")


def test_failure_message_identifies_the_leg():
    with pytest.raises(Block07GenesisError, match="Investec"):
        Block07SovereignGenesisOrchestrator._require_success(
            {"status": "0x0"}, "Investec"
        )


# ── Anchor window ────────────────────────────────────────────────────────────


@pytest.mark.parametrize(
    "block_number", [SOVEREIGN_ANCHOR_BLOCK, SOVEREIGN_ANCHOR_WINDOW_END, 10]
)
def test_blocks_inside_the_anchor_window_are_accepted(block_number):
    assert orch()._require_anchor_window(block_number, "SARB") is None


@pytest.mark.parametrize(
    "block_number",
    [SOVEREIGN_ANCHOR_BLOCK - 1, SOVEREIGN_ANCHOR_WINDOW_END + 1, 0, 10**6],
)
def test_blocks_outside_the_anchor_window_fail_closed(block_number):
    with pytest.raises(
        Block07GenesisError, match="outside the sovereign anchor window"
    ):
        orch()._require_anchor_window(block_number, "SARB")


def test_anchor_window_bounds_are_the_documented_ones():
    assert (SOVEREIGN_ANCHOR_BLOCK, SOVEREIGN_ANCHOR_WINDOW_END) == (7, 14)


@pytest.mark.parametrize("raw", ["NaN", "sNaN", "Infinity", "-Infinity"])
def test_nonfinite_burn_tokens_are_rejected(raw):
    with pytest.raises(Block07GenesisError, match="finite"):
        orch({"BLOCK07_M1_BURN_TOKENS": raw})._resolve_burn_config()


@pytest.mark.parametrize("precision", [6, 28, 80])
def test_burn_scaling_preserves_all_digits(precision):
    instance = orch()
    instance._m1_burn_base_units = None
    instance._m1_burn_tokens = Decimal("123456789012345678901234567890.123456")
    with localcontext() as context:
        context.prec = precision
        assert (
            instance._resolve_burn_base_units(6) == 123456789012345678901234567890123456
        )


def test_burn_scaling_never_rounds_fractional_base_units():
    instance = orch()
    instance._m1_burn_base_units = None
    instance._m1_burn_tokens = Decimal("123456789012345678901234567890.1234567")
    with localcontext() as context:
        context.prec = 6
        with pytest.raises(Block07GenesisError, match="without rounding"):
            instance._resolve_burn_base_units(6)


@pytest.mark.parametrize("base_units", [True, 1.5, 0, -1, 2**256])
def test_burn_base_units_must_fit_uint256(base_units):
    instance = orch()
    instance._m1_burn_base_units = base_units
    with pytest.raises(Block07GenesisError, match="uint256"):
        instance._resolve_burn_base_units(6)


def test_burn_base_units_accepts_uint256_maximum():
    instance = orch()
    instance._m1_burn_base_units = 2**256 - 1
    assert instance._resolve_burn_base_units(6) == 2**256 - 1


# ── Chain linkage (§3): the anchor block's parent ────────────────────────────

PARENT = "0x" + "a" * 64


def test_parent_hash_is_read_from_the_anchor_block():
    seen = {}

    def rpc(method, params):
        seen["method"], seen["params"] = method, params
        return {"hash": "0x" + "b" * 64, "parentHash": PARENT}

    assert orch(rpc=rpc)._get_block_parent_hash(7) == PARENT
    assert seen["method"] == "eth_getBlockByNumber"
    assert seen["params"] == ["0x7", False]


def test_missing_block_fails_closed():
    with pytest.raises(Block07GenesisError, match="not found on chain"):
        orch(rpc=lambda *_: None)._get_block_parent_hash(7)


@pytest.mark.parametrize(
    "block",
    [
        {"hash": "0x" + "b" * 64},
        {"parentHash": None},
        {"parentHash": ""},
        {"parentHash": 7},
        {"parentHash": "no-0x-prefix"},
    ],
)
def test_unusable_parent_hash_refuses_to_seal(block):
    # An unlinkable pack must never be sealed as if its lineage were known.
    with pytest.raises(Block07GenesisError, match="parentHash"):
        orch(rpc=lambda *_: block)._get_block_parent_hash(7)
