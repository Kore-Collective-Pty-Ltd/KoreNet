"""Tests for the Phase-2 reorg / MPC / risk-oracle sovereign-core modules."""

from __future__ import annotations

import hashlib
import hmac

import pytest

from korenet_infrastructure.sovereign_crypto_core import (
    AggregateRisk,
    BlockRef,
    KeyShareHolder,
    MpcCustodyError,
    MpcQuorum,
    ReorgError,
    ReorgEvent,
    ReorgMonitor,
    RiskOracleError,
    RiskOracleMesh,
    RiskSignal,
    RiskVerdict,
    SignatureShare,
    ThresholdPolicy,
)

# --------------------------------------------------------------------------- #
# #40 Reorg monitor
# --------------------------------------------------------------------------- #


def _blk(height: int, block_hash: str, parent: str) -> BlockRef:
    return BlockRef(height=height, block_hash=block_hash, parent_hash=parent)


def test_linear_chain_no_reorg():
    mon = ReorgMonitor("ETH", max_reorg_depth=2)
    assert mon.observe(_blk(1, "a", "genesis")) is None
    assert mon.observe(_blk(2, "b", "a")) is None
    assert mon.observe(_blk(3, "c", "b")) is None
    assert mon.head_height == 3


def test_reorg_detected_and_reported():
    mon = ReorgMonitor("ETH", max_reorg_depth=2)
    mon.observe(_blk(1, "a", "genesis"))
    mon.observe(_blk(2, "b", "a"))
    mon.observe(_blk(3, "c", "b"))
    event = mon.observe(_blk(2, "b2", "a"))  # fork at height 2
    assert isinstance(event, ReorgEvent)
    assert event.fork_height == 2
    assert event.depth == 2  # heights 2 and 3 dropped
    assert set(event.dropped_hashes) == {"b", "c"}
    # canonical head now at replaced height 2
    assert mon.head_height == 2
    assert mon.is_canonical("b2", 2)
    assert not mon.is_canonical("b", 2)
    assert not mon.is_canonical("c", 3)
    assert mon.observe(_blk(3, "c2", "b2")) is None
    assert mon.is_rollback_safe("a", 1)


def test_rollback_safe_requires_burial_beyond_max_depth():
    mon = ReorgMonitor("ETH", max_reorg_depth=2)
    mon.observe(_blk(1, "a", "genesis"))
    mon.observe(_blk(2, "b", "a"))
    mon.observe(_blk(3, "c", "b"))
    # block at height 1 has 3 confirmations > max_reorg_depth 2 -> safe
    assert mon.is_rollback_safe("a", 1)
    # block at height 2 has 2 confirmations == max_reorg_depth -> NOT safe
    assert not mon.is_rollback_safe("b", 2)
    # head block never safe
    assert not mon.is_rollback_safe("c", 3)


def test_non_canonical_block_never_safe():
    mon = ReorgMonitor("ETH", max_reorg_depth=1)
    mon.observe(_blk(1, "a", "genesis"))
    mon.observe(_blk(2, "b", "a"))
    mon.observe(_blk(3, "c", "b"))
    mon.observe(_blk(2, "b2", "a"))  # reorg drops b/c
    # 'b' is no longer canonical -> never safe even if it looks buried
    assert not mon.is_rollback_safe("b", 2)


@pytest.mark.parametrize(
    "candidate",
    [
        _blk(4, "d", "unrelated"),
        _blk(4, "d", ""),
        _blk(5, "e", "c"),
        _blk(2, "b2", "unrelated"),
        _blk(2, "b", "unrelated"),
        _blk(1, "a2", "unrelated"),
        _blk(0, "earlier", ""),
    ],
)
def test_disconnected_observation_preserves_reorg_state(candidate):
    mon = ReorgMonitor("ETH", max_reorg_depth=2)
    history = [_blk(1, "a", "genesis"), _blk(2, "b", "a"), _blk(3, "c", "b")]
    for block in history:
        mon.observe(block)
    with pytest.raises(ReorgError):
        mon.observe(candidate)
    assert mon.head_height == 3
    assert all(mon.is_canonical(block.block_hash, block.height) for block in history)
    assert mon.confirmations(1) == 3
    assert mon.is_rollback_safe("a", 1)
    assert not mon.is_rollback_safe("b", 2)
    assert mon.observe(_blk(4, "d", "c")) is None


def test_reorg_checkpoint_and_duplicate_preserve_continuity():
    mon = ReorgMonitor("ETH", max_reorg_depth=2)
    mon.observe(_blk(100, "checkpoint", "prior"))
    mon.observe(_blk(101, "head", "checkpoint"))
    assert mon.observe(_blk(100, "checkpoint", "prior")) is None
    assert mon.head_height == 101
    event = mon.observe(_blk(100, "replacement", "prior"))
    assert event is not None
    assert event.dropped_hashes == ["checkpoint", "head"]
    assert mon.head_height == 100
    assert mon.observe(_blk(101, "new-head", "replacement")) is None


def test_confirmations_require_observed_connected_history():
    mon = ReorgMonitor("ETH", max_reorg_depth=2)
    assert mon.confirmations(100) == 0
    mon.observe(_blk(100, "checkpoint", "prior"))
    mon.observe(_blk(101, "head", "checkpoint"))
    for height in (-1, 0, 99, 102):
        assert mon.confirmations(height) == 0
        assert not mon.is_rollback_safe("prior", height)
    assert mon.confirmations(100) == 2
    with pytest.raises(ReorgError):
        mon.observe(_blk(103, "disconnected", "head"))
    assert mon.confirmations(100) == 2
    assert not mon.is_rollback_safe("checkpoint", 100)
    mon.observe(_blk(102, "connected", "head"))
    assert mon.confirmations(100) == 3
    assert mon.is_rollback_safe("checkpoint", 100)


def test_invalid_max_depth_rejected():
    with pytest.raises(ReorgError):
        ReorgMonitor("ETH", max_reorg_depth=0)


def test_negative_height_rejected():
    with pytest.raises(ReorgError):
        BlockRef(height=-1, block_hash="a", parent_hash="p")


# --------------------------------------------------------------------------- #
# #15 MPC threshold custody
# --------------------------------------------------------------------------- #

_SHARE_KEYS = {
    "alice": b"alice-key",
    "bob": b"bob-key",
    "carol": b"carol-key",
}


def _make_share(holder: str, message: bytes) -> SignatureShare:
    mac = hmac.new(_SHARE_KEYS[holder], message, hashlib.sha256).digest()
    return SignatureShare(holder_id=holder, share=mac)


def _share_verifier(holder_id: str, message: bytes, share: bytes) -> bool:
    key = _SHARE_KEYS.get(holder_id)
    if key is None:
        return False
    expected = hmac.new(key, message, hashlib.sha256).digest()
    return hmac.compare_digest(expected, share)


def _policy() -> ThresholdPolicy:
    return ThresholdPolicy(
        threshold=2,
        holders=(
            KeyShareHolder("alice"),
            KeyShareHolder("bob"),
            KeyShareHolder("carol"),
        ),
    )


def test_quorum_met_issues_record():
    q = MpcQuorum(_policy(), _share_verifier)
    msg = b"move-funds"
    rec = q.combine(msg, [_make_share("alice", msg), _make_share("bob", msg)])
    assert rec.achieved_weight == 2
    assert rec.participating_holders == ["alice", "bob"]
    assert rec.message_hash == hashlib.sha256(msg).hexdigest()
    assert len(rec.record_hash) == 64


def test_quorum_not_met_fails_closed():
    q = MpcQuorum(_policy(), _share_verifier)
    msg = b"move-funds"
    with pytest.raises(MpcCustodyError):
        q.combine(msg, [_make_share("alice", msg)])


def test_invalid_share_dropped():
    q = MpcQuorum(_policy(), _share_verifier)
    msg = b"move-funds"
    bad = SignatureShare(holder_id="bob", share=b"garbage")
    with pytest.raises(MpcCustodyError):
        q.combine(msg, [_make_share("alice", msg), bad])


def test_unknown_holder_ignored():
    q = MpcQuorum(_policy(), _share_verifier)
    msg = b"move-funds"
    ghost = SignatureShare(holder_id="mallory", share=b"x")
    with pytest.raises(MpcCustodyError):
        q.combine(msg, [_make_share("alice", msg), ghost])


def test_duplicate_holder_counted_once():
    q = MpcQuorum(_policy(), _share_verifier)
    msg = b"move-funds"
    with pytest.raises(MpcCustodyError):
        q.combine(msg, [_make_share("alice", msg), _make_share("alice", msg)])


def test_weighted_threshold():
    policy = ThresholdPolicy(
        threshold=3,
        holders=(KeyShareHolder("alice", weight=3), KeyShareHolder("bob", weight=1)),
    )
    q = MpcQuorum(policy, _share_verifier)
    msg = b"m"
    rec = q.combine(msg, [_make_share("alice", msg)])
    assert rec.achieved_weight == 3


def test_threshold_exceeds_total_weight_rejected():
    with pytest.raises(MpcCustodyError):
        ThresholdPolicy(threshold=5, holders=(KeyShareHolder("alice"),))


def test_missing_verifier_rejected():
    with pytest.raises(MpcCustodyError):
        MpcQuorum(_policy(), None)  # type: ignore[arg-type]


# --------------------------------------------------------------------------- #
# #33 Risk-oracle mesh
# --------------------------------------------------------------------------- #


def _allow_probe(ctx):
    return RiskSignal("velocity", 10, RiskVerdict.ALLOW, "ok")


def _review_probe(ctx):
    return RiskSignal("exposure", 55, RiskVerdict.REVIEW, "elevated")


def _block_probe(ctx):
    return RiskSignal("sanctions", 100, RiskVerdict.BLOCK, "sdn hit")


def test_most_severe_verdict_wins():
    mesh = RiskOracleMesh()
    mesh.register("velocity", _allow_probe)
    mesh.register("exposure", _review_probe)
    result = mesh.assess({})
    assert result.verdict == RiskVerdict.REVIEW
    assert result.max_score == 55
    assert not result.allowed


def test_block_dominates():
    mesh = RiskOracleMesh()
    mesh.register("velocity", _allow_probe)
    mesh.register("sanctions", _block_probe)
    result = mesh.assess({})
    assert result.verdict == RiskVerdict.BLOCK
    assert result.max_score == 100


def test_all_allow_is_allowed():
    mesh = RiskOracleMesh()
    mesh.register("velocity", _allow_probe)
    result = mesh.assess({})
    assert result.allowed
    assert result.verdict == RiskVerdict.ALLOW


def test_probe_exception_fails_closed_to_block():
    def boom(ctx):
        raise RuntimeError("feed down")

    mesh = RiskOracleMesh()
    mesh.register("velocity", _allow_probe)
    mesh.register("chain", boom)
    result = mesh.assess({})
    assert result.verdict == RiskVerdict.BLOCK
    assert any("treated as BLOCK" in s.reason for s in result.signals)


def test_no_probes_registered_fails_closed():
    mesh = RiskOracleMesh()
    with pytest.raises(RiskOracleError):
        mesh.assess({})


def test_duplicate_probe_registration_rejected():
    mesh = RiskOracleMesh()
    mesh.register("velocity", _allow_probe)
    with pytest.raises(RiskOracleError):
        mesh.register("velocity", _allow_probe)


def test_score_out_of_range_rejected():
    with pytest.raises(RiskOracleError):
        RiskSignal("x", 150, RiskVerdict.ALLOW, "bad")


def test_aggregate_to_dict_shape():
    mesh = RiskOracleMesh()
    mesh.register("velocity", _allow_probe)
    mesh.register("exposure", _review_probe)
    d = mesh.assess({}).to_dict()
    assert d["verdict"] == "REVIEW"
    assert len(d["signals"]) == 2
