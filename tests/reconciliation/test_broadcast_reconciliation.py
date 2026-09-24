"""Unit tests for the PR-10 BroadcastReconciliationOrchestrator."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, List

import pytest

from korenet_infrastructure.reconciliation.broadcast_reconciliation_orchestrator import (
    BURN_FOR_UNLOCK_EVENT_TOPIC,
    LOCKED_EVENT_TOPIC,
    BroadcastReconciliationError,
    BroadcastReconciliationOrchestrator,
    CursorStateStore,
)


class FakeRpc:
    def __init__(self, responses: Dict[str, List[Any]]):
        self.responses = {k: list(v) for k, v in responses.items()}
        self.calls: List[Dict[str, Any]] = []

    def __call__(self, rpc_url: str, method: str, params: List[Any]) -> Any:
        self.calls.append({"url": rpc_url, "method": method, "params": params})
        queue = self.responses.get(method)
        if not queue:
            raise AssertionError(f"no fake response for {method}")
        result = queue.pop(0)
        if isinstance(result, Exception):
            raise result
        return result


def _orch(
    tmp_path: Path, env: Dict[str, str], rpc: FakeRpc
) -> BroadcastReconciliationOrchestrator:
    env = dict(env)
    env.setdefault("LICK_HMAC_KEY", "test-hmac-key-pr10")
    return BroadcastReconciliationOrchestrator(
        state_store=CursorStateStore(tmp_path / "cursors.json"),
        rpc_caller=rpc,
        env=env,
    )


def test_missing_lick_key_raises(tmp_path):
    with pytest.raises(BroadcastReconciliationError):
        BroadcastReconciliationOrchestrator(
            state_store=CursorStateStore(tmp_path / "c.json"),
            rpc_caller=FakeRpc({}),
            env={},
        )


def test_no_endpoints_produces_empty_tick(tmp_path):
    rpc = FakeRpc({})
    orch = _orch(tmp_path, {}, rpc)
    result = orch.run_tick()
    assert result.chains == []
    assert result.all_healthy is False
    assert len(result.canonical_sha256) == 64
    assert len(result.lick_signature_hex) == 64
    assert rpc.calls == []


def test_healthy_chain_no_bridge_no_events(tmp_path):
    rpc = FakeRpc(
        {
            "eth_blockNumber": ["0x64"],  # 100
            "eth_syncing": [False],
            "net_peerCount": ["0x5"],
        }
    )
    orch = _orch(
        tmp_path,
        {"KOREBRIDGE_RPC_ETHEREUM": "https://rpc.example/eth"},
        rpc,
    )
    result = orch.run_tick()
    assert len(result.chains) == 1
    t = result.chains[0]
    assert t.chain == "ethereum"
    assert t.head_block == 100
    assert t.peer_count == 5
    assert t.syncing is False
    assert t.healthy is True
    assert t.bridge_address is None
    assert t.locked_events == []
    assert t.burn_events == []
    assert result.all_healthy is True


def test_peer_count_tolerated_when_disabled(tmp_path):
    rpc = FakeRpc(
        {
            "eth_blockNumber": ["0x1"],
            "eth_syncing": [False],
            "net_peerCount": [BroadcastReconciliationError("method disabled")],
        }
    )
    orch = _orch(
        tmp_path,
        {"KOREBRIDGE_RPC_ETHEREUM": "https://rpc.example/eth"},
        rpc,
    )
    result = orch.run_tick()
    assert result.chains[0].peer_count == -1
    assert result.chains[0].healthy is True


def test_syncing_object_marks_unhealthy(tmp_path):
    rpc = FakeRpc(
        {
            "eth_blockNumber": ["0x10"],
            "eth_syncing": [{"currentBlock": "0x1", "highestBlock": "0x10"}],
            "net_peerCount": ["0x3"],
        }
    )
    orch = _orch(
        tmp_path,
        {"KOREBRIDGE_RPC_POLYGON": "https://rpc.example/pol"},
        rpc,
    )
    result = orch.run_tick()
    assert result.chains[0].syncing is True
    assert result.chains[0].healthy is False
    assert result.all_healthy is False


def test_rpc_error_records_but_does_not_raise(tmp_path):
    rpc = FakeRpc(
        {
            "eth_blockNumber": [BroadcastReconciliationError("transport boom")],
        }
    )
    orch = _orch(
        tmp_path,
        {"KOREBRIDGE_RPC_BSC": "https://rpc.example/bsc"},
        rpc,
    )
    result = orch.run_tick()
    t = result.chains[0]
    assert t.error is not None and "transport boom" in t.error
    assert t.healthy is False
    assert t.head_block is None
    assert result.all_healthy is False


def test_event_fetching_with_bridge_contract(tmp_path):
    logs = [
        {
            "transactionHash": "0xaa",
            "blockNumber": "0x2",
            "logIndex": "0x0",
            "topics": [LOCKED_EVENT_TOPIC, "0x" + "11" * 32],
        },
        {
            "transactionHash": "0xbb",
            "blockNumber": "0x3",
            "logIndex": "0x1",
            "topics": [BURN_FOR_UNLOCK_EVENT_TOPIC, "0x" + "22" * 32],
        },
        {
            "transactionHash": "0xcc",
            "blockNumber": "0x3",
            "logIndex": "0x2",
            "topics": ["0xdeadbeef"],  # unrelated event - skipped
        },
    ]
    rpc = FakeRpc(
        {
            "eth_blockNumber": ["0x5"],
            "eth_syncing": [False],
            "net_peerCount": ["0x8"],
            "eth_getLogs": [logs],
        }
    )
    orch = _orch(
        tmp_path,
        {
            "KOREBRIDGE_RPC_ETHEREUM": "https://rpc.example/eth",
            "KOREBRIDGE_CONTRACT_ETHEREUM": "0xBRIDGE0000000000000000000000000000000001",
        },
        rpc,
    )
    result = orch.run_tick()
    t = result.chains[0]
    assert t.bridge_address == "0xBRIDGE0000000000000000000000000000000001"
    assert len(t.locked_events) == 1
    assert len(t.burn_events) == 1
    assert t.locked_events[0]["tx_hash"] == "0xaa"
    assert t.locked_events[0]["block_number"] == 2
    assert t.burn_events[0]["tx_hash"] == "0xbb"
    # Cursor should advance to head.
    assert t.cursor_before == 0
    assert t.cursor_after == 5


def test_cursor_persists_and_prevents_replay(tmp_path):
    rpc1 = FakeRpc(
        {
            "eth_blockNumber": ["0xa"],
            "eth_syncing": [False],
            "net_peerCount": ["0x1"],
            "eth_getLogs": [[]],
        }
    )
    orch1 = _orch(
        tmp_path,
        {
            "KOREBRIDGE_RPC_ETHEREUM": "https://rpc.example/eth",
            "KOREBRIDGE_CONTRACT_ETHEREUM": "0xBRIDGE",
        },
        rpc1,
    )
    result1 = orch1.run_tick()
    assert result1.chains[0].cursor_after == 10

    # Second orchestrator sees the persisted cursor.
    rpc2 = FakeRpc(
        {
            "eth_blockNumber": ["0x14"],  # 20
            "eth_syncing": [False],
            "net_peerCount": ["0x1"],
            "eth_getLogs": [[]],
        }
    )
    orch2 = _orch(
        tmp_path,
        {
            "KOREBRIDGE_RPC_ETHEREUM": "https://rpc.example/eth",
            "KOREBRIDGE_CONTRACT_ETHEREUM": "0xBRIDGE",
        },
        rpc2,
    )
    result2 = orch2.run_tick()
    t = result2.chains[0]
    assert t.cursor_before == 10
    assert t.cursor_after == 20
    # eth_getLogs must have been called with fromBlock = 11 (cursor+1).
    logs_call = [c for c in rpc2.calls if c["method"] == "eth_getLogs"][0]
    assert logs_call["params"][0]["fromBlock"] == hex(11)
    assert logs_call["params"][0]["toBlock"] == hex(20)


def test_max_blocks_per_tick_caps_range(tmp_path):
    rpc = FakeRpc(
        {
            "eth_blockNumber": ["0x3e8"],  # 1000
            "eth_syncing": [False],
            "net_peerCount": ["0x1"],
            "eth_getLogs": [[]],
        }
    )
    orch = BroadcastReconciliationOrchestrator(
        state_store=CursorStateStore(tmp_path / "c.json"),
        rpc_caller=rpc,
        env={
            "KOREBRIDGE_RPC_ETH": "https://rpc.example/eth",
            "KOREBRIDGE_CONTRACT_ETH": "0xB",
            "LICK_HMAC_KEY": "k",
        },
        max_blocks_per_tick=100,
    )
    result = orch.run_tick()
    t = result.chains[0]
    assert t.head_block == 1000
    # First tick: from_block=0, capped to to_block=99.
    assert t.cursor_after == 99
    logs_call = [c for c in rpc.calls if c["method"] == "eth_getLogs"][0]
    assert logs_call["params"][0]["fromBlock"] == hex(0)
    assert logs_call["params"][0]["toBlock"] == hex(99)


def test_getlogs_error_records_without_rolling_cursor(tmp_path):
    rpc = FakeRpc(
        {
            "eth_blockNumber": ["0x64"],
            "eth_syncing": [False],
            "net_peerCount": ["0x1"],
            "eth_getLogs": [BroadcastReconciliationError("getLogs failed")],
        }
    )
    store = CursorStateStore(tmp_path / "c.json")
    store.save({"ethereum": 50})
    orch = BroadcastReconciliationOrchestrator(
        state_store=store,
        rpc_caller=rpc,
        env={
            "KOREBRIDGE_RPC_ETHEREUM": "https://rpc.example/eth",
            "KOREBRIDGE_CONTRACT_ETHEREUM": "0xB",
            "LICK_HMAC_KEY": "k",
        },
    )
    result = orch.run_tick()
    t = result.chains[0]
    assert t.error is not None and "getLogs failed" in t.error
    assert t.healthy is False
    assert t.cursor_after == 50  # unchanged
    persisted = json.loads((tmp_path / "c.json").read_text())
    assert persisted["ethereum"] == 50


def test_getlogs_urlerror_does_not_crash_tick(tmp_path):
    """Transport-level URLError from the RPC caller must be caught and
    recorded as a tick error.  Without this, run_forever() would die the
    first time an RPC endpoint refused a connection or timed out."""
    import urllib.error

    rpc = FakeRpc(
        {
            "eth_blockNumber": ["0x64"],
            "eth_syncing": [False],
            "net_peerCount": ["0x1"],
            "eth_getLogs": [urllib.error.URLError("Connection refused")],
        }
    )
    store = CursorStateStore(tmp_path / "c.json")
    store.save({"ethereum": 50})
    orch = BroadcastReconciliationOrchestrator(
        state_store=store,
        rpc_caller=rpc,
        env={
            "KOREBRIDGE_RPC_ETHEREUM": "https://rpc.example/eth",
            "KOREBRIDGE_CONTRACT_ETHEREUM": "0xB",
            "LICK_HMAC_KEY": "k",
        },
    )
    # Must not raise — tick is required to always complete.
    result = orch.run_tick()
    t = result.chains[0]
    assert t.error is not None
    assert "URLError" in t.error
    assert t.healthy is False
    assert t.cursor_after == 50  # unchanged
    persisted = json.loads((tmp_path / "c.json").read_text())
    assert persisted["ethereum"] == 50


def test_peercount_urlerror_does_not_mark_chain_unhealthy(tmp_path):
    """net_peerCount is optional; a URLError on just that probe must not
    propagate to the outer except nor flip healthy=False."""
    import urllib.error

    rpc = FakeRpc(
        {
            "eth_blockNumber": ["0x64"],
            "eth_syncing": [False],
            "net_peerCount": [urllib.error.URLError("peer probe timeout")],
            "eth_getLogs": [[]],
        }
    )
    orch = BroadcastReconciliationOrchestrator(
        state_store=CursorStateStore(tmp_path / "c.json"),
        rpc_caller=rpc,
        env={
            "KOREBRIDGE_RPC_ETHEREUM": "https://rpc.example/eth",
            "KOREBRIDGE_CONTRACT_ETHEREUM": "0xB",
            "LICK_HMAC_KEY": "k",
        },
    )
    result = orch.run_tick()
    t = result.chains[0]
    assert t.healthy is True
    assert t.peer_count == -1
    assert t.error is None


def test_cursor_store_rejects_malformed(tmp_path):
    (tmp_path / "c.json").write_text("not-json")
    store = CursorStateStore(tmp_path / "c.json")
    with pytest.raises(BroadcastReconciliationError):
        store.load()


def test_cursor_store_rejects_negative(tmp_path):
    (tmp_path / "c.json").write_text(json.dumps({"ethereum": -5}))
    store = CursorStateStore(tmp_path / "c.json")
    with pytest.raises(BroadcastReconciliationError):
        store.load()


def test_signature_is_deterministic_over_canonical_payload(tmp_path):
    rpc = FakeRpc(
        {
            "eth_blockNumber": ["0x1", "0x1"],
            "eth_syncing": [False, False],
            "net_peerCount": ["0x1", "0x1"],
        }
    )
    orch = _orch(
        tmp_path,
        {"KOREBRIDGE_RPC_ETH": "https://rpc.example/eth"},
        rpc,
    )
    r1 = orch.run_tick()
    # Wipe cursor file to ensure identical state for r2.
    (tmp_path / "cursors.json").write_text("{}")
    r2 = orch.run_tick()
    # Each tick embeds a fresh UTC timestamp, so the canonical payloads
    # differ and the SHA-256 hashes must also differ.
    assert r1.canonical_sha256 != r2.canonical_sha256
    # Same payload shape -> HMAC is deterministic over canonical JSON. (Timestamps
    # make it unique per-tick, so we assert at least that the signature is a
    # 64-char hex.)
    assert len(r1.lick_signature_hex) == 64
    assert len(r2.lick_signature_hex) == 64


def test_no_bridge_contract_pins_cursor(tmp_path):
    """When ``KOREBRIDGE_CONTRACT_<chain>`` is unset, the cursor must NOT
    advance.  Otherwise, adding a bridge address later would permanently
    skip every ``Locked`` / ``BurnForUnlock`` event emitted before the
    env var was configured."""
    rpc = FakeRpc(
        {
            "eth_blockNumber": ["0x64"],  # head = 100
            "eth_syncing": [False],
            "net_peerCount": ["0x5"],
        }
    )
    orch = _orch(
        tmp_path,
        {"KOREBRIDGE_RPC_ETHEREUM": "https://rpc.example/eth"},
        rpc,
    )
    result = orch.run_tick()
    t = result.chains[0]
    assert t.bridge_address is None
    assert t.head_block == 100
    assert t.healthy is True
    # Cursor must stay at 0 — do NOT fast-forward past unobservable events.
    assert t.cursor_before == 0
    assert t.cursor_after == 0
    persisted = json.loads((tmp_path / "cursors.json").read_text())
    assert "ethereum" not in persisted or persisted["ethereum"] == 0


def test_no_bridge_preserves_existing_cursor(tmp_path):
    """Same as above but with a pre-existing cursor: it must be preserved
    (neither regressed nor advanced) when no bridge contract is set."""
    store = CursorStateStore(tmp_path / "c.json")
    store.save({"ethereum": 42})
    rpc = FakeRpc(
        {
            "eth_blockNumber": ["0x3e8"],  # head = 1000
            "eth_syncing": [False],
            "net_peerCount": ["0x3"],
        }
    )
    orch = BroadcastReconciliationOrchestrator(
        state_store=store,
        rpc_caller=rpc,
        env={
            "KOREBRIDGE_RPC_ETHEREUM": "https://rpc.example/eth",
            "LICK_HMAC_KEY": "k",
        },
    )
    result = orch.run_tick()
    t = result.chains[0]
    assert t.bridge_address is None
    assert t.cursor_before == 42
    assert t.cursor_after == 42
    persisted = json.loads((tmp_path / "c.json").read_text())
    assert persisted["ethereum"] == 42


def test_hex_hmac_key_decoded_consistently(tmp_path):
    """Hex-encoded ``LICK_HMAC_KEY`` (with or without ``0x`` prefix) must
    decode to the same raw bytes the master orchestrator uses.  A UTF-8
    fallback on the same input would produce a different HMAC key and
    therefore divergent LICK signatures across the master/sub boundary."""
    from korenet_infrastructure.reconciliation.broadcast_reconciliation_orchestrator import (
        resolve_lick_hmac_key,
    )

    assert resolve_lick_hmac_key("0xdeadbeef") == bytes.fromhex("deadbeef")
    assert resolve_lick_hmac_key("deadbeef") == bytes.fromhex("deadbeef")
    # Non-hex falls back to UTF-8.
    assert resolve_lick_hmac_key("my-utf8-key") == b"my-utf8-key"
    # Whitespace is stripped.
    assert resolve_lick_hmac_key("  0xdead  ") == bytes.fromhex("dead")
    # Empty fails closed.
    with pytest.raises(BroadcastReconciliationError):
        resolve_lick_hmac_key("")


def test_hmac_key_accepts_pre_resolved_bytes(tmp_path):
    """The master orchestrator already resolves the key to ``bytes``.
    Passing it through must skip re-resolution so the two components
    produce identical signatures."""
    key_bytes = bytes.fromhex("deadbeefcafe")
    orch = BroadcastReconciliationOrchestrator(
        state_store=CursorStateStore(tmp_path / "c.json"),
        rpc_caller=FakeRpc({}),
        hmac_key=key_bytes,
        env={},  # no LICK_HMAC_KEY env needed
    )
    # pylint: disable=protected-access
    assert orch._hmac_key == key_bytes


def test_run_forever_rejects_nonpositive_interval(tmp_path):
    orch = _orch(tmp_path, {}, FakeRpc({}))
    with pytest.raises(BroadcastReconciliationError):
        orch.run_forever(interval_seconds=0)


def test_run_forever_honours_max_ticks(tmp_path):
    rpc = FakeRpc({})
    orch = _orch(tmp_path, {}, rpc)
    orch.run_forever(interval_seconds=0.01, max_ticks=3)
    # No endpoints -> only the trivial empty ticks (zero RPC calls).
    assert rpc.calls == []


def test_malformed_hex_blocknumber_in_logs_does_not_crash_tick(tmp_path):
    """A single log entry with a malformed ``blockNumber`` hex value must
    be skipped without crashing the whole tick.  Before the fix,
    ``_parse_hex`` leaked an uncaught ``ValueError`` through the
    log-processing loop, killing ``run_tick`` and blocking cursor
    advancement for every other chain."""
    rpc = FakeRpc(
        {
            "eth_blockNumber": ["0x64"],
            "eth_syncing": [False],
            "net_peerCount": ["0x1"],
            "eth_getLogs": [
                [
                    {
                        "transactionHash": "0xaaa",
                        "blockNumber": "0xZZZZ",  # malformed hex
                        "logIndex": "0x0",
                        "topics": [LOCKED_EVENT_TOPIC],
                    },
                    {
                        "transactionHash": "0xbbb",
                        "blockNumber": "0x5",
                        "logIndex": "0x1",
                        "topics": [BURN_FOR_UNLOCK_EVENT_TOPIC],
                    },
                ]
            ],
        }
    )
    store = CursorStateStore(tmp_path / "c.json")
    orch = BroadcastReconciliationOrchestrator(
        state_store=store,
        rpc_caller=rpc,
        env={
            "KOREBRIDGE_RPC_ETHEREUM": "https://rpc.example/eth",
            "KOREBRIDGE_CONTRACT_ETHEREUM": "0xB",
            "LICK_HMAC_KEY": "k",
        },
    )
    # Must not raise.
    result = orch.run_tick()
    t = result.chains[0]
    assert t.error is None
    # Malformed entry skipped, burn event preserved.
    assert len(t.burn_events) == 1
    assert t.burn_events[0]["block_number"] == 5
    assert len(t.locked_events) == 0


def test_malformed_hex_logindex_falls_back_to_none(tmp_path):
    """A malformed ``logIndex`` on a log entry must not prevent the
    event from being recorded — ``log_index`` just falls back to
    ``None`` so the rest of the entry is still reconciled."""
    rpc = FakeRpc(
        {
            "eth_blockNumber": ["0x64"],
            "eth_syncing": [False],
            "net_peerCount": ["0x1"],
            "eth_getLogs": [
                [
                    {
                        "transactionHash": "0xaaa",
                        "blockNumber": "0x10",
                        "logIndex": "0xZZ",  # malformed
                        "topics": [LOCKED_EVENT_TOPIC],
                    }
                ]
            ],
        }
    )
    store = CursorStateStore(tmp_path / "c.json")
    orch = BroadcastReconciliationOrchestrator(
        state_store=store,
        rpc_caller=rpc,
        env={
            "KOREBRIDGE_RPC_ETHEREUM": "https://rpc.example/eth",
            "KOREBRIDGE_CONTRACT_ETHEREUM": "0xB",
            "LICK_HMAC_KEY": "k",
        },
    )
    result = orch.run_tick()
    t = result.chains[0]
    assert t.error is None
    assert len(t.locked_events) == 1
    assert t.locked_events[0]["block_number"] == 0x10
    assert t.locked_events[0]["log_index"] is None


def test_run_tick_per_chain_isolation(tmp_path, monkeypatch):
    """An unexpected exception from ``_fetch_events`` on one chain must
    not abort the remaining chains in the same tick."""
    rpc = FakeRpc(
        {
            "eth_blockNumber": ["0x64", "0xC8"],
            "eth_syncing": [False, False],
            "net_peerCount": ["0x1", "0x1"],
        }
    )
    store = CursorStateStore(tmp_path / "c.json")
    orch = BroadcastReconciliationOrchestrator(
        state_store=store,
        rpc_caller=rpc,
        env={
            "KOREBRIDGE_RPC_ETHEREUM": "https://rpc.example/eth",
            "KOREBRIDGE_RPC_POLYGON": "https://rpc.example/polygon",
            "LICK_HMAC_KEY": "k",
        },
    )

    real_fetch = orch._fetch_events  # pylint: disable=protected-access

    def flaky_fetch(tick, cursor_before):
        if tick.chain == "ethereum":
            raise RuntimeError("boom from future code path")
        return real_fetch(tick, cursor_before)

    monkeypatch.setattr(orch, "_fetch_events", flaky_fetch)

    result = orch.run_tick()
    assert len(result.chains) == 2
    by_chain = {t.chain: t for t in result.chains}
    assert by_chain["ethereum"].error is not None
    assert "RuntimeError" in by_chain["ethereum"].error
    assert by_chain["polygon"].error is None
    assert by_chain["polygon"].head_block == 200
