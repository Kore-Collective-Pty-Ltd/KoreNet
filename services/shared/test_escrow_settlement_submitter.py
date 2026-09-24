"""Fail-closed tests for the escrow settlement submitter.

The properties worth testing here are the refusals. A submitter that releases
funds on a fabricated acknowledgement is the exact defect the bank-acknowledgement
guard exists to prevent, so each test below asserts that a missing or
self-issued acknowledgement stops the submission before any chain access.
"""

from __future__ import annotations

import os
import sys

import pytest

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from bank_acknowledgement_guard import (  # noqa: E402
    BankAcknowledgementUnverifiedError,
)
from escrow_settlement_submitter import (  # noqa: E402
    _SECP256K1_HALF_N,
    _SECP256K1_N,
    EscrowSubmissionRefused,
    _encode_confirm_settlement,
    _to_bytes32,
    submit_settlement_confirmation,
)

_KORE_ID = "0x" + "11" * 32


@pytest.fixture(autouse=True)
def _clear_ack_env(monkeypatch):
    for name in (
        "KORE_BANK_ACKNOWLEDGEMENTS",
        "KORE_BANK_ACKNOWLEDGEMENTS_FILE",
        "KORE_BANK_ACK_EVIDENCE_URL",
    ):
        monkeypatch.delenv(name, raising=False)


def _configure_chain(monkeypatch):
    monkeypatch.setenv("KORE_ESCROW_RPC_URL", "http://korechain.invalid:8545")
    monkeypatch.setenv("KORE_ESCROW_CONTRACT", "0x" + "22" * 20)
    monkeypatch.setenv(
        "KORE_ORACLE_KEY_URL", "https://kv.vault.azure.net/keys/korechain-token-owner"
    )
    monkeypatch.setenv("KORE_ESCROW_CHAIN_ID", "7777")
    monkeypatch.setenv("KORE_ESCROW_GENESIS_HASH", "0x" + "bb" * 32)


def test_refuses_without_any_acknowledgement(monkeypatch):
    _configure_chain(monkeypatch)
    with pytest.raises(BankAcknowledgementUnverifiedError):
        submit_settlement_confirmation(
            kore_id=_KORE_ID, counterparty="SAMOS", payment_reference="UETR-1"
        )


def test_refuses_acknowledgement_delivered_over_an_internal_channel(monkeypatch):
    _configure_chain(monkeypatch)
    monkeypatch.setenv(
        "KORE_BANK_ACKNOWLEDGEMENTS",
        '{"SAMOS:UETR-1": {"reference": "RTGS-1", "source": "SAMOS",'
        ' "channel": "KORENET_SENTINEL"}}',
    )
    with pytest.raises(BankAcknowledgementUnverifiedError):
        submit_settlement_confirmation(
            kore_id=_KORE_ID, counterparty="SAMOS", payment_reference="UETR-1"
        )


def test_refuses_acknowledgement_missing_a_counterparty_reference(monkeypatch):
    _configure_chain(monkeypatch)
    monkeypatch.setenv(
        "KORE_BANK_ACKNOWLEDGEMENTS",
        '{"SAMOS:UETR-1": {"reference": "", "source": "SAMOS", "channel": "SWIFT"}}',
    )
    with pytest.raises(BankAcknowledgementUnverifiedError):
        submit_settlement_confirmation(
            kore_id=_KORE_ID, counterparty="SAMOS", payment_reference="UETR-1"
        )


def test_caller_cannot_supply_a_settlement_reference():
    """settlementRef must come from the counterparty, so there is no parameter."""
    import inspect

    parameters = inspect.signature(submit_settlement_confirmation).parameters
    assert "settlement_ref" not in parameters
    assert "settlementRef" not in parameters


def test_refuses_unconfigured_chain_target(monkeypatch):
    monkeypatch.setenv(
        "KORE_BANK_ACKNOWLEDGEMENTS",
        '{"SAMOS:UETR-1": {"reference": "RTGS-1", "source": "MT910",'
        ' "channel": "SWIFT"}}',
    )
    monkeypatch.delenv("KORE_ESCROW_RPC_URL", raising=False)
    with pytest.raises(EscrowSubmissionRefused, match="KORE_ESCROW_RPC_URL"):
        submit_settlement_confirmation(
            kore_id=_KORE_ID, counterparty="SAMOS", payment_reference="UETR-1"
        )


def test_rejects_a_malformed_kore_id(monkeypatch):
    _configure_chain(monkeypatch)
    monkeypatch.setenv(
        "KORE_BANK_ACKNOWLEDGEMENTS",
        '{"SAMOS:UETR-1": {"reference": "RTGS-1", "source": "MT910",'
        ' "channel": "SWIFT"}}',
    )
    with pytest.raises(EscrowSubmissionRefused, match="32 bytes"):
        submit_settlement_confirmation(
            kore_id="0xdeadbeef", counterparty="SAMOS", payment_reference="UETR-1"
        )


def test_to_bytes32_round_trip():
    assert _to_bytes32(_KORE_ID, "kore_id") == bytes.fromhex("11" * 32)


def test_calldata_carries_the_confirm_settlement_selector():
    from eth_utils import keccak

    data = _encode_confirm_settlement(
        bytes.fromhex("11" * 32), "RTGS-REF-1", bytes.fromhex("22" * 32)
    )
    assert data[:4] == keccak(b"confirmSettlement(bytes32,string,bytes32)")[:4]
    assert b"RTGS-REF-1" in data


def test_low_s_boundary_is_the_curve_halfway_point():
    """A high-s signature is non-canonical and would be rejected by the node."""
    assert _SECP256K1_HALF_N * 2 + 1 == _SECP256K1_N


def test_genesis_hash_is_required_because_chain_id_is_ambiguous(monkeypatch):
    """korenet and korenetprod both report chainId 7777 with different genesis.

    Only korenetprod carries the escrow contracts, so chain id alone cannot
    identify the target and the submitter must refuse without a genesis pin.
    """
    _configure_chain(monkeypatch)
    monkeypatch.delenv("KORE_ESCROW_GENESIS_HASH", raising=False)
    monkeypatch.setenv(
        "KORE_BANK_ACKNOWLEDGEMENTS",
        '{"SAMOS:UETR-1": {"reference": "RTGS-1", "source": "MT910",'
        ' "channel": "SWIFT"}}',
    )
    with pytest.raises(EscrowSubmissionRefused, match="KORE_ESCROW_GENESIS_HASH"):
        submit_settlement_confirmation(
            kore_id=_KORE_ID, counterparty="SAMOS", payment_reference="UETR-1"
        )
