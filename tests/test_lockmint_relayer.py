"""Unit tests for LockMintRelayer (PR-8) — pure-logic tests (no RPC)."""

from __future__ import annotations

import os

import pytest
from eth_account import Account
from eth_account.messages import encode_defunct
from web3 import Web3

from korenet_infrastructure.bridges.lockmint_relayer import (
    BurnEvent,
    FederationSigner,
    LockEvent,
    LockMintRelayer,
    RelayerError,
)

# ──────────────────────────────────────────────────────────────────────
# Event dataclass recipient decoding


def _addr_to_bytes32(addr: str) -> bytes:
    raw = bytes.fromhex(addr[2:])
    if len(raw) != 20:
        raise ValueError("addr must be 20 bytes")
    return b"\x00" * 12 + raw


def test_lock_event_recipient_address_happy_path() -> None:
    addr = "0x00000000000000000000000000000000000000AA"
    e = LockEvent(
        lock_id=1,
        asset="0x" + "11" * 20,
        depositor="0x" + "22" * 20,
        amount=1000,
        dest_chain_id=7777,
        dest_recipient=_addr_to_bytes32(addr),
        block_number=1,
        tx_hash="0x" + "aa" * 32,
    )
    assert e.recipient_address() == Web3.to_checksum_address(addr)


def test_lock_event_recipient_rejects_non_evm() -> None:
    bad = b"\xff" + b"\x00" * 11 + bytes.fromhex("AA" * 20)
    e = LockEvent(
        lock_id=1,
        asset="0x" + "11" * 20,
        depositor="0x" + "22" * 20,
        amount=1000,
        dest_chain_id=7777,
        dest_recipient=bad,
        block_number=1,
        tx_hash="0x" + "aa" * 32,
    )
    with pytest.raises(RelayerError, match="non-EVM destination"):
        e.recipient_address()


def test_lock_event_recipient_rejects_wrong_length() -> None:
    e = LockEvent(
        lock_id=1,
        asset="0x" + "11" * 20,
        depositor="0x" + "22" * 20,
        amount=1000,
        dest_chain_id=7777,
        dest_recipient=b"\x00" * 16,
        block_number=1,
        tx_hash="0x" + "aa" * 32,
    )
    with pytest.raises(RelayerError, match="32 bytes"):
        e.recipient_address()


def test_burn_event_recipient_address_happy_path() -> None:
    addr = "0x00000000000000000000000000000000000000BB"
    e = BurnEvent(
        burn_id=1,
        wrapped="0x" + "11" * 20,
        burner="0x" + "22" * 20,
        amount=1000,
        origin_chain_id=7777,
        origin_recipient=_addr_to_bytes32(addr),
        block_number=1,
        tx_hash="0x" + "aa" * 32,
    )
    assert e.recipient_address() == Web3.to_checksum_address(addr)


def test_burn_event_recipient_rejects_non_evm() -> None:
    bad = b"\xff" + b"\x00" * 11 + bytes.fromhex("BB" * 20)
    e = BurnEvent(
        burn_id=1,
        wrapped="0x" + "11" * 20,
        burner="0x" + "22" * 20,
        amount=1000,
        origin_chain_id=7777,
        origin_recipient=bad,
        block_number=1,
        tx_hash="0x" + "aa" * 32,
    )
    with pytest.raises(RelayerError, match="non-EVM origin"):
        e.recipient_address()


# ──────────────────────────────────────────────────────────────────────
# Federation signer + EIP-191 signing


def _make_relayer_bare(signers):
    """Bypass __init__ (which requires RPC) for pure-logic _sign testing."""
    r = object.__new__(LockMintRelayer)
    r._signers = list(signers)
    return r


def _mk_signer() -> FederationSigner:
    acct = Account.create()
    return FederationSigner(
        private_key=acct.key.hex(),
        address=Web3.to_checksum_address(acct.address),
    )


def test_sign_produces_recoverable_eip191_signatures() -> None:
    signers = [_mk_signer() for _ in range(3)]
    r = _make_relayer_bare(signers)
    digest = Web3.keccak(text="test-digest-1")
    assert len(digest) == 32

    d_out, sigs, addrs = r._sign(digest)
    assert d_out == digest
    assert len(sigs) == 3 and len(addrs) == 3

    msg = encode_defunct(primitive=digest)
    for sig, expected in zip(sigs, addrs):
        recovered = Account.recover_message(msg, signature=sig)
        assert Web3.to_checksum_address(recovered) == expected


def test_sign_rejects_non_32_byte_digest() -> None:
    r = _make_relayer_bare([_mk_signer()])
    with pytest.raises(RelayerError, match="32 bytes"):
        r._sign(b"\x00" * 31)


def test_sign_rejects_duplicate_signer() -> None:
    s = _mk_signer()
    r = _make_relayer_bare([s, s])
    digest = Web3.keccak(text="test-digest-2")
    with pytest.raises(RelayerError, match="duplicate signer"):
        r._sign(digest)


# ──────────────────────────────────────────────────────────────────────
# Fail-closed factory


_REQUIRED_ENV_VARS = [
    "KORE_RELAYER_SOURCE_RPC",
    "KORE_RELAYER_DEST_RPC",
    "KORE_RELAYER_VAULT_ADDRESS",
    "KORE_RELAYER_BRIDGE_ADDRESS",
    "KORE_RELAYER_SUBMITTER_KEY",
    "KORE_RELAYER_FEDERATION_KEYS",
]


def test_from_environment_fails_closed_on_missing_env(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    for k in _REQUIRED_ENV_VARS:
        monkeypatch.delenv(k, raising=False)
    with pytest.raises(RelayerError):
        LockMintRelayer.from_environment()
