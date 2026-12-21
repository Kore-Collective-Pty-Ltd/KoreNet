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


# ──────────────────────────────────────────────────────────────────────
# Retry + dead-letter book-keeping on RelayerError (PR-8 hotfix)


class _StubEth:
    def __init__(self, bn: int) -> None:
        self.block_number = bn


class _StubW3:
    def __init__(self, bn: int) -> None:
        self.eth = _StubEth(bn)


def _make_relayer_for_tick(max_retries: int = 3) -> LockMintRelayer:
    r = object.__new__(LockMintRelayer)
    r._source = _StubW3(100)
    r._dest = _StubW3(200)
    r._confs = 0
    r._max_blocks = 1000
    r._last_scanned_source_block = 0
    r._last_scanned_dest_block = 0
    r._max_event_retries = max_retries
    r._source_event_attempts = {}
    r._dest_event_attempts = {}
    r._source_dead_letters = {}
    r._dest_dead_letters = {}
    r._source_completed = {}
    r._dest_completed = {}
    return r


def _mk_lock(lock_id: int, block: int) -> LockEvent:
    return LockEvent(
        lock_id=lock_id,
        asset="0x" + "11" * 20,
        depositor="0x" + "22" * 20,
        amount=1,
        dest_chain_id=7777,
        dest_recipient=_addr_to_bytes32("0x" + "AA" * 20),
        block_number=block,
        tx_hash="0x" + "bb" * 32,
    )


def _mk_burn(burn_id: int, origin_chain_id: int, block: int) -> BurnEvent:
    return BurnEvent(
        burn_id=burn_id,
        wrapped="0x" + "11" * 20,
        burner="0x" + "22" * 20,
        amount=1,
        origin_chain_id=origin_chain_id,
        origin_recipient=_addr_to_bytes32("0x" + "BB" * 20),
        block_number=block,
        tx_hash="0x" + "cc" * 32,
    )


def test_tick_transient_lock_failure_does_not_advance_cursor(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    r = _make_relayer_for_tick(max_retries=3)
    events = [_mk_lock(1, block=10), _mk_lock(2, block=20)]

    monkeypatch.setattr(r, "scan_locks", lambda from_b, to_b: list(events))
    monkeypatch.setattr(r, "scan_burns", lambda from_b, to_b: [])

    def _fail(ev):
        raise RelayerError("transient gas estimation failure")

    monkeypatch.setattr(r, "relay_lock", _fail)
    monkeypatch.setattr(r, "relay_burn", _fail)

    res = r.tick()
    assert res == {"mints": [], "releases": []}
    # The earliest unresolved event lives at block 10, so the cursor must
    # stay at block 9 so we retry it on the next tick.
    assert r._last_scanned_source_block == 9
    assert r._source_event_attempts == {1: 1, 2: 1}
    assert r._source_dead_letters == {}


def test_tick_permanent_failure_dead_letters_then_advances(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    r = _make_relayer_for_tick(max_retries=2)
    event = _mk_lock(99, block=42)
    monkeypatch.setattr(r, "scan_locks", lambda from_b, to_b: [event])
    monkeypatch.setattr(r, "scan_burns", lambda from_b, to_b: [])
    monkeypatch.setattr(
        r,
        "relay_lock",
        lambda ev: (_ for _ in ()).throw(RelayerError("quorum shortfall")),
    )
    monkeypatch.setattr(
        r,
        "relay_burn",
        lambda ev: (_ for _ in ()).throw(RelayerError("unused")),
    )

    # Tick 1: attempts=1, cursor pinned at block 41.
    r.tick()
    assert r._source_event_attempts == {99: 1}
    assert r._last_scanned_source_block == 41
    assert r._source_dead_letters == {}

    # Tick 2: attempts=2 == max_retries → event is dead-lettered and the
    # cursor is free to advance past it.
    r.tick()
    assert r._source_event_attempts == {}
    assert 99 in r._source_dead_letters
    assert r._source_dead_letters[99]["attempts"] == 2
    # source_ready=100, max_blocks=1000, from_b=42, to_b=100 → cursor=100
    assert r._last_scanned_source_block == 100
    assert r.dead_letters()["source"][0]["lock_id"] == 99


def test_tick_successful_relay_clears_attempts(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    r = _make_relayer_for_tick(max_retries=3)
    ev = _mk_lock(7, block=15)
    r._source_event_attempts[7] = 1  # prior transient failure

    monkeypatch.setattr(r, "scan_locks", lambda from_b, to_b: [ev])
    monkeypatch.setattr(r, "scan_burns", lambda from_b, to_b: [])

    sentinel = object()
    monkeypatch.setattr(r, "relay_lock", lambda e: sentinel)
    monkeypatch.setattr(r, "relay_burn", lambda e: sentinel)

    res = r.tick()
    assert res["mints"] == [sentinel]
    assert r._source_event_attempts == {}
    assert r._last_scanned_source_block == 100


def test_tick_burn_failure_tracks_origin_chain_and_burn_id(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    r = _make_relayer_for_tick(max_retries=2)
    burn_a = _mk_burn(burn_id=1, origin_chain_id=1, block=120)
    burn_b = _mk_burn(burn_id=1, origin_chain_id=2, block=150)

    monkeypatch.setattr(r, "scan_locks", lambda from_b, to_b: [])
    monkeypatch.setattr(r, "scan_burns", lambda from_b, to_b: [burn_a, burn_b])
    monkeypatch.setattr(
        r,
        "relay_burn",
        lambda ev: (_ for _ in ()).throw(RelayerError("nonce clash")),
    )
    monkeypatch.setattr(r, "relay_lock", lambda ev: None)

    r.tick()
    # Both burns are tracked independently under (origin_chain_id, burn_id).
    assert r._dest_event_attempts == {(1, 1): 1, (2, 1): 1}
    # Cursor stays at block 119 (one before the earliest unresolved burn).
    assert r._last_scanned_dest_block == 119


def test_tick_mixed_success_failure_same_block_skips_completed_on_rescan(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """When one event succeeds and a sibling in the same block fails, the
    cursor pins back.  On the next tick, scan_locks returns both events
    again; the already-relayed one must be skipped (not treated as a
    fresh failure that accumulates retry attempts and eventually gets
    false dead-lettered)."""
    r = _make_relayer_for_tick(max_retries=3)
    ev_ok = _mk_lock(100, block=10)
    ev_bad = _mk_lock(101, block=10)
    fail_count = {"bad": 0}

    def _scan_locks(from_b: int, to_b: int) -> list:
        return [ev_ok, ev_bad]

    monkeypatch.setattr(r, "scan_locks", _scan_locks)
    monkeypatch.setattr(r, "scan_burns", lambda a, b: [])

    def _relay_lock(ev):
        if ev.lock_id == 100:
            return object()
        fail_count["bad"] += 1
        raise RelayerError("transient failure")

    monkeypatch.setattr(r, "relay_lock", _relay_lock)
    monkeypatch.setattr(r, "relay_burn", lambda ev: None)

    # Tick 1: ev_ok relayed, ev_bad fails, cursor pinned at block 9.
    r.tick()
    assert r._source_completed == {100: 10}
    assert r._source_event_attempts == {101: 1}
    assert r._last_scanned_source_block == 9

    # Tick 2: re-scan returns both events.  ev_ok must be skipped so its
    # retry counter stays at zero; only ev_bad increments.
    r.tick()
    assert r._source_event_attempts == {101: 2}
    assert 100 not in r._source_event_attempts
    assert 100 not in r._source_dead_letters
    # Only two actual on-chain submissions for ev_bad, one per tick.
    assert fail_count["bad"] == 2

    # Tick 3: ev_bad reaches max_retries → dead-lettered, cursor advances
    # past block 10 and the completed set is pruned.
    r.tick()
    assert 101 in r._source_dead_letters
    assert r._last_scanned_source_block == 100  # from source_ready=100
    assert r._source_completed == {}  # pruned since block 10 < cursor


# ──────────────────────────────────────────────────────────────────────
# RPC URL redaction (PR-8 hotfix)


def test_redact_rpc_url_removes_api_key_path() -> None:
    from korenet_infrastructure.bridges.lockmint_genesis_orchestrator import (
        _public_chain_info,
        _redact_rpc_url,
    )

    assert (
        _redact_rpc_url("https://mainnet.infura.io/v3/SECRET_API_KEY")
        == "https://mainnet.infura.io/[redacted]"
    )
    assert (
        _redact_rpc_url("https://eth-mainnet.g.alchemy.com/v2/xyz123abc")
        == "https://eth-mainnet.g.alchemy.com/[redacted]"
    )
    # userinfo credentials stripped (hostname only)
    assert (
        _redact_rpc_url("https://user:pass@node.example/v1/key")
        == "https://node.example/[redacted]"
    )
    # bare host, no path → no redaction sentinel
    assert _redact_rpc_url("https://mainnet.infura.io") == "https://mainnet.infura.io"
    # malformed input (no hostname) → conservative redaction
    assert _redact_rpc_url("not a url at all") == "[redacted]"
    # empty / non-str passes through
    assert _redact_rpc_url("") == ""
    assert _redact_rpc_url(None) is None


def test_public_chain_info_redacts_rpc_and_strips_w3() -> None:
    from korenet_infrastructure.bridges.lockmint_genesis_orchestrator import (
        _public_chain_info,
    )

    cfg = {
        "chain_id": 7777,
        "rpc": "https://mainnet.infura.io/v3/SUPER_SECRET",
        "w3": object(),
        "vault": "0x" + "11" * 20,
    }
    out = _public_chain_info(cfg)
    assert "w3" not in out
    assert out["rpc"] == "https://mainnet.infura.io/[redacted]"
    assert out["chain_id"] == 7777
    assert out["vault"] == "0x" + "11" * 20
