"""Phase-2 tests: cross-chain message bus (#10), trust-minimized bridge (#9),
DvP/PvP atomic settlement (#25), movement hardening (#42).

Run:
    python -m pytest tests/test_sovereign_bridge_core.py -q
"""

from __future__ import annotations

import pytest

from korenet_infrastructure.sovereign_crypto_core import (
    ApprovalSignature,
    AssetClass,
    AtomicSettlement,
    AtomicSettlementEngine,
    AtomicSettlementError,
    BridgeError,
    BridgeLane,
    CrossChainError,
    CrossChainMessage,
    CrossChainMessageBus,
    CustodyPolicyEngine,
    CustodyPolicyRule,
    LaneStatus,
    MessageStatus,
    MovementGuard,
    MovementGuardError,
    MovementKind,
    MovementRequest,
    OperationEnvelope,
    OperationStatus,
    ProofReference,
    ProofType,
    SettlementLeg,
    SettlementType,
    TrustMinimizedBridge,
)


def _msg(nonce: int = 1, expiry: int = 1000, source: str = "eth", dest: str = "kore"):
    return CrossChainMessage(
        message_id=f"m-{nonce}",
        source_domain=source,
        dest_domain=dest,
        nonce=nonce,
        uetr=OperationEnvelope.new_uetr(),
        payload={"amt": 10},
        expiry_epoch=expiry,
        proof=ProofReference(ProofType.BRIDGE_MESSAGE, "ref-1", verified=True),
    )


# ── cross-chain message bus (#10) ───────────────────────────────────────
def test_message_accept_then_ack():
    bus = CrossChainMessageBus()
    m = _msg()
    assert bus.accept(m, now_epoch=10) == MessageStatus.ACCEPTED
    assert bus.ack(m.message_id) == MessageStatus.ACKED


def test_message_replay_rejected():
    bus = CrossChainMessageBus()
    bus.accept(_msg(nonce=5), now_epoch=10)
    with pytest.raises(CrossChainError):
        bus.accept(_msg(nonce=5), now_epoch=11)  # same (source, nonce)


def test_message_expiry_rejected():
    bus = CrossChainMessageBus()
    with pytest.raises(CrossChainError):
        bus.accept(_msg(nonce=7, expiry=100), now_epoch=100)  # now >= expiry


def test_message_rejects_bad_uetr():
    with pytest.raises(CrossChainError):
        CrossChainMessage(
            message_id="x",
            source_domain="a",
            dest_domain="b",
            nonce=1,
            uetr="bad",
            payload={},
            expiry_epoch=1,
        )


def test_ack_requires_accepted_state():
    bus = CrossChainMessageBus()
    with pytest.raises(CrossChainError):
        bus.ack("never-seen")


# ── trust-minimized bridge (#9) ─────────────────────────────────────────
def _bridge(verifier=lambda m: True, threshold=3):
    bus = CrossChainMessageBus()
    bridge = TrustMinimizedBridge(bus, verifier, quarantine_threshold=threshold)
    bridge.register_lane(
        BridgeLane(
            lane_id="eth-kore",
            source_domain="eth",
            dest_domain="kore",
            dest_allowlist=frozenset({"vault-1"}),
            rate_limit_per_window=2,
            window_seconds=60,
        )
    )
    return bridge


def test_bridge_happy_path():
    bridge = _bridge()
    res = bridge.transfer(
        "eth-kore", _msg(nonce=1), destination="vault-1", now_epoch=10
    )
    assert res["status"] == "ACCEPTED"


def test_bridge_blocks_non_allowlisted_destination():
    bridge = _bridge()
    with pytest.raises(BridgeError):
        bridge.transfer("eth-kore", _msg(nonce=1), destination="evil", now_epoch=10)


def test_bridge_emergency_halt_blocks_all():
    bridge = _bridge()
    bridge.emergency_halt = True
    with pytest.raises(BridgeError):
        bridge.transfer("eth-kore", _msg(nonce=1), destination="vault-1", now_epoch=10)


def test_bridge_rate_limit_enforced():
    bridge = _bridge()
    bridge.transfer("eth-kore", _msg(nonce=1), destination="vault-1", now_epoch=10)
    bridge.transfer("eth-kore", _msg(nonce=2), destination="vault-1", now_epoch=11)
    with pytest.raises(BridgeError):
        bridge.transfer("eth-kore", _msg(nonce=3), destination="vault-1", now_epoch=12)


def test_bridge_failed_proof_scores_and_quarantines():
    bridge = _bridge(verifier=lambda m: False, threshold=2)
    for n in (1, 2):
        with pytest.raises(BridgeError):
            bridge.transfer(
                "eth-kore", _msg(nonce=n), destination="vault-1", now_epoch=10 + n
            )
    assert bridge.lane_status("eth-kore") == LaneStatus.QUARANTINED
    assert bridge.risk_score("eth-kore") >= 2


def test_bridge_requires_verifier():
    with pytest.raises(BridgeError):
        TrustMinimizedBridge(CrossChainMessageBus(), None)


# ── DvP/PvP atomic settlement (#25) ─────────────────────────────────────
def _legs(with_proof=True):
    p = (
        ProofReference(ProofType.LEDGER_ANCHOR, "a", verified=True)
        if with_proof
        else None
    )
    a = SettlementLeg("legA", "d1", "c1", "BTC", 100, proof=p)
    b = SettlementLeg("legB", "d2", "c2", "ZAR", 5_000_00, proof=p)
    return a, b


def _settlement(with_proof=True):
    a, b = _legs(with_proof)
    return AtomicSettlement(
        settlement_id="s1",
        uetr=OperationEnvelope.new_uetr(),
        settlement_type=SettlementType.DVP,
        leg_a=a,
        leg_b=b,
    )


def test_atomic_both_legs_verify_final():
    eng = AtomicSettlementEngine()
    s = _settlement()
    assert eng.execute(s, verify_leg=lambda leg: True) == OperationStatus.FINAL


def test_atomic_one_leg_fails_rejects_all():
    eng = AtomicSettlementEngine()
    s = _settlement()
    with pytest.raises(AtomicSettlementError):
        eng.execute(s, verify_leg=lambda leg: leg.leg_id == "legA")
    assert s.status == OperationStatus.REJECTED


def test_atomic_missing_proof_rejected():
    eng = AtomicSettlementEngine()
    s = _settlement(with_proof=False)
    with pytest.raises(AtomicSettlementError):
        eng.execute(s, verify_leg=lambda leg: True)
    assert s.status == OperationStatus.REJECTED


def test_leg_rejects_same_debit_credit():
    with pytest.raises(AtomicSettlementError):
        SettlementLeg("l", "same", "same", "BTC", 1)


def test_leg_rejects_non_positive_amount():
    with pytest.raises(AtomicSettlementError):
        SettlementLeg("l", "d", "c", "BTC", 0)


# ── movement hardening (#42) ────────────────────────────────────────────
def _custody_engine():
    eng = CustodyPolicyEngine()
    eng.add_rule(
        CustodyPolicyRule(
            asset_class=AssetClass.STABLECOIN,
            min_minor_units=0,
            max_minor_units=None,
            jurisdictions=frozenset({"ZA"}),
            kinds=frozenset({MovementKind.VAULT_WITHDRAWAL}),
            required_signers=2,
            cooling_period_seconds=100,
            dual_confirmation=True,
        )
    )
    return eng


def _request(now=0):
    return MovementRequest(
        request_id="r1",
        asset_class=AssetClass.STABLECOIN,
        amount_minor=1_000_00,
        currency="ZAR",
        jurisdiction="ZA",
        kind=MovementKind.VAULT_WITHDRAWAL,
        source_vault="vault-1",
        destination="acct-9",
        requested_at_epoch=now,
    )


def _guard(checker):
    return MovementGuard(_custody_engine(), checker)


def test_movement_authorized_with_quorum_and_cooldown():
    # signature checker accepts any signer whose signature == its id bytes
    guard = _guard(lambda sid, data, sig: sig == sid.encode())
    req = _request(now=0)
    approvals = [
        ApprovalSignature("alice", b"alice"),
        ApprovalSignature("bob", b"bob"),
    ]
    receipt = guard.authorize(req, approvals, now_epoch=200)
    assert receipt.required_signers == 2
    assert receipt.approving_signers == ["alice", "bob"]
    assert receipt.receipt_hash


def test_movement_blocked_before_cooldown():
    guard = _guard(lambda sid, data, sig: True)
    req = _request(now=0)
    with pytest.raises(MovementGuardError):
        guard.authorize(
            req,
            [ApprovalSignature("a", b""), ApprovalSignature("b", b"")],
            now_epoch=50,
        )


def test_movement_insufficient_signers():
    guard = _guard(lambda sid, data, sig: True)
    req = _request(now=0)
    with pytest.raises(MovementGuardError):
        guard.authorize(req, [ApprovalSignature("solo", b"")], now_epoch=200)


def test_movement_duplicate_signer_not_double_counted():
    guard = _guard(lambda sid, data, sig: True)
    req = _request(now=0)
    with pytest.raises(MovementGuardError):
        guard.authorize(
            req,
            [ApprovalSignature("alice", b""), ApprovalSignature("alice", b"")],
            now_epoch=200,
        )


def test_movement_invalid_signature_rejected():
    guard = _guard(lambda sid, data, sig: False)  # all signatures invalid
    req = _request(now=0)
    with pytest.raises(MovementGuardError):
        guard.authorize(
            req,
            [ApprovalSignature("alice", b"x"), ApprovalSignature("bob", b"y")],
            now_epoch=200,
        )


def test_movement_emergency_stop_blocks():
    guard = _guard(lambda sid, data, sig: True)
    guard.emergency_stop = True
    with pytest.raises(MovementGuardError):
        guard.authorize(_request(), [], now_epoch=200)


def test_movement_denied_by_custody_policy():
    guard = _guard(lambda sid, data, sig: True)
    # US jurisdiction has no matching rule -> custody DENY -> guard blocks
    req = MovementRequest(
        request_id="r2",
        asset_class=AssetClass.STABLECOIN,
        amount_minor=100,
        currency="USD",
        jurisdiction="US",
        kind=MovementKind.VAULT_WITHDRAWAL,
        source_vault="v",
        destination="d",
        requested_at_epoch=0,
    )
    with pytest.raises(MovementGuardError):
        guard.authorize(req, [], now_epoch=200)
