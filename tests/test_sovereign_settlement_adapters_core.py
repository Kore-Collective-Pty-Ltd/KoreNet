"""Tests for the Phase-2 settlement-adapter sovereign-core modules.

Covers #8 ZK verification gateway, #7 DA / rollup settlement adapter,
and #17 BTC UTXO rail hardening.
"""

from __future__ import annotations

import pytest

from korenet_infrastructure.sovereign_crypto_core import (
    CoinSelectionResult,
    DaCommitment,
    DaError,
    DaStatus,
    DataAvailabilityAdapter,
    OperationStatus,
    ProofSystem,
    RollupBatch,
    RollupKind,
    SpendIntent,
    SpendTracker,
    Utxo,
    UtxoError,
    UtxoSelector,
    ZkGatewayError,
    ZkProof,
    ZkVerificationGateway,
)

# --------------------------------------------------------------------------- #
# #8 ZK verification gateway
# --------------------------------------------------------------------------- #


def _proof(system=ProofSystem.GROTH16, proof=b"\x01") -> ZkProof:
    return ZkProof(
        system=system,
        verifying_key_id="vk-1",
        public_inputs=("root", "amount"),
        proof=proof,
    )


def test_unwired_system_rejected_fail_closed():
    gw = ZkVerificationGateway()
    assert not gw.is_wired(ProofSystem.GROTH16)
    verdict = gw.verify(_proof())
    assert not verdict.accepted
    assert "rejected" in verdict.reason.lower() or "verifier error" in verdict.reason


def test_wired_verifier_accepts():
    gw = ZkVerificationGateway()
    gw.register(ProofSystem.GROTH16, lambda p: p.proof == b"\x01")
    assert gw.is_wired(ProofSystem.GROTH16)
    assert gw.verify(_proof(proof=b"\x01")).accepted


def test_wired_verifier_rejects_bad_proof():
    gw = ZkVerificationGateway()
    gw.register(ProofSystem.GROTH16, lambda p: p.proof == b"\x01")
    v = gw.verify(_proof(proof=b"\x02"))
    assert not v.accepted
    assert "false" in v.reason


def test_verifier_exception_fails_closed():
    gw = ZkVerificationGateway()

    def boom(p):
        raise RuntimeError("backend down")

    gw.register(ProofSystem.STARK, boom)
    v = gw.verify(_proof(system=ProofSystem.STARK))
    assert not v.accepted
    assert "verifier error" in v.reason


def test_empty_proof_bytes_rejected():
    with pytest.raises(ZkGatewayError):
        _proof(proof=b"")


def test_empty_public_inputs_rejected():
    with pytest.raises(ZkGatewayError):
        ZkProof(
            system=ProofSystem.PLONK,
            verifying_key_id="vk",
            public_inputs=(),
            proof=b"\x01",
        )


# --------------------------------------------------------------------------- #
# #7 DA / rollup settlement adapter
# --------------------------------------------------------------------------- #


def _commit(batch_id="b1") -> DaCommitment:
    return DaCommitment(
        batch_id=batch_id, namespace="ns", commitment_hash="c" * 8, height=100
    )


def _optimistic(batch_id="b1", window=600, submitted=1000) -> RollupBatch:
    return RollupBatch(
        batch_id=batch_id,
        uetr="U" * 36,
        kind=RollupKind.OPTIMISTIC,
        tx_root="root",
        submitted_at_epoch=submitted,
        challenge_window_seconds=window,
        da_commitment=_commit(batch_id),
    )


def _validity(batch_id="b2") -> RollupBatch:
    return RollupBatch(
        batch_id=batch_id,
        uetr="U" * 36,
        kind=RollupKind.VALIDITY,
        tx_root="root",
        submitted_at_epoch=1000,
        challenge_window_seconds=0,
        da_commitment=_commit(batch_id),
    )


def test_da_unavailable_rejected():
    adapter = DataAvailabilityAdapter(lambda c: DaStatus.UNAVAILABLE)
    res = adapter.finalize(_optimistic(), now_epoch=2000)
    assert res.status == OperationStatus.REJECTED
    assert res.da_status == DaStatus.UNAVAILABLE


def test_da_pending_is_pending():
    adapter = DataAvailabilityAdapter(lambda c: DaStatus.PENDING)
    res = adapter.finalize(_optimistic(), now_epoch=2000)
    assert res.status == OperationStatus.PENDING


def test_optimistic_before_window_is_provisional():
    adapter = DataAvailabilityAdapter(lambda c: DaStatus.AVAILABLE)
    res = adapter.finalize(_optimistic(window=600, submitted=1000), now_epoch=1300)
    assert res.status == OperationStatus.PROVISIONAL


def test_optimistic_after_window_is_final():
    adapter = DataAvailabilityAdapter(lambda c: DaStatus.AVAILABLE)
    res = adapter.finalize(_optimistic(window=600, submitted=1000), now_epoch=1600)
    assert res.status == OperationStatus.FINAL


def test_validity_valid_proof_is_final():
    adapter = DataAvailabilityAdapter(
        lambda c: DaStatus.AVAILABLE, validity_verifier=lambda b, p: p == b"good"
    )
    res = adapter.finalize(_validity(), now_epoch=2000, validity_proof=b"good")
    assert res.status == OperationStatus.FINAL


def test_validity_invalid_proof_rejected():
    adapter = DataAvailabilityAdapter(
        lambda c: DaStatus.AVAILABLE, validity_verifier=lambda b, p: False
    )
    res = adapter.finalize(_validity(), now_epoch=2000, validity_proof=b"bad")
    assert res.status == OperationStatus.REJECTED


def test_validity_missing_proof_is_provisional():
    adapter = DataAvailabilityAdapter(
        lambda c: DaStatus.AVAILABLE, validity_verifier=lambda b, p: True
    )
    res = adapter.finalize(_validity(), now_epoch=2000, validity_proof=None)
    assert res.status == OperationStatus.PROVISIONAL


def test_validity_without_verifier_fails_closed():
    adapter = DataAvailabilityAdapter(lambda c: DaStatus.AVAILABLE)
    with pytest.raises(DaError):
        adapter.finalize(_validity(), now_epoch=2000, validity_proof=b"x")


def test_missing_da_checker_rejected():
    with pytest.raises(DaError):
        DataAvailabilityAdapter(None)  # type: ignore[arg-type]


def test_commitment_batch_mismatch_rejected():
    with pytest.raises(DaError):
        RollupBatch(
            batch_id="b1",
            uetr="U" * 36,
            kind=RollupKind.OPTIMISTIC,
            tx_root="root",
            submitted_at_epoch=1000,
            challenge_window_seconds=600,
            da_commitment=_commit("other"),
        )


# --------------------------------------------------------------------------- #
# #17 BTC UTXO rail hardening
# --------------------------------------------------------------------------- #


def _u(txid: str, vout: int, amt: int, conf: int = 6, frozen: bool = False) -> Utxo:
    return Utxo(txid=txid, vout=vout, amount_sat=amt, confirmations=conf, frozen=frozen)


def test_deterministic_smallest_first_selection():
    sel = UtxoSelector(min_confirmations=1)
    utxos = [_u("a", 0, 100_000), _u("b", 0, 5_000), _u("c", 0, 3_000)]
    res = sel.select(utxos, target_sat=6_000, fee_sat=1_000)
    # need 7000 -> 3000 + 5000 = 8000
    assert res.outpoints == ("c:0", "b:0")
    assert res.total_in_sat == 8_000
    assert res.change_sat == 1_000


def test_frozen_and_underconfirmed_excluded():
    sel = UtxoSelector(min_confirmations=3)
    utxos = [
        _u("a", 0, 10_000, frozen=True),
        _u("b", 0, 10_000, conf=1),
        _u("c", 0, 10_000, conf=6),
    ]
    res = sel.select(utxos, target_sat=5_000, fee_sat=1_000)
    assert res.outpoints == ("c:0",)


def test_insufficient_funds_fails_closed():
    sel = UtxoSelector()
    with pytest.raises(UtxoError):
        sel.select([_u("a", 0, 1_000)], target_sat=5_000, fee_sat=500)


def test_dust_change_folded_into_fee():
    sel = UtxoSelector()
    # total 6_400; need target 5_000 + fee 1_000 = 6_000; change 400 < dust 546
    res = sel.select([_u("a", 0, 6_400)], target_sat=5_000, fee_sat=1_000)
    assert res.change_sat == 0
    assert res.fee_sat == 1_400


def test_duplicate_utxo_rejected():
    sel = UtxoSelector()
    with pytest.raises(UtxoError):
        sel.select([_u("a", 0, 10_000), _u("a", 0, 10_000)], 5_000, 500)


def test_zero_amount_utxo_rejected():
    with pytest.raises(UtxoError):
        Utxo(txid="a", vout=0, amount_sat=0, confirmations=1)


def test_rbf_replacement_requires_higher_fee_and_conflict():
    tracker = SpendTracker()
    orig = SpendIntent(intent_id="i1", outpoints=("a:0", "b:0"), fee_sat=1_000)
    tracker.register(orig)
    bump = SpendIntent(
        intent_id="i2",
        outpoints=("a:0", "c:0"),
        fee_sat=2_000,
        rbf=True,
        replaces="i1",
    )
    tracker.register(bump)
    assert tracker.is_replaced("i1")
    assert not tracker.live("i1")
    assert tracker.live("i2")


def test_rbf_lower_fee_rejected():
    tracker = SpendTracker()
    tracker.register(SpendIntent(intent_id="i1", outpoints=("a:0",), fee_sat=2_000))
    with pytest.raises(UtxoError):
        tracker.register(
            SpendIntent(
                intent_id="i2",
                outpoints=("a:0",),
                fee_sat=1_000,
                rbf=True,
                replaces="i1",
            )
        )


def test_rbf_without_conflict_rejected():
    tracker = SpendTracker()
    tracker.register(SpendIntent(intent_id="i1", outpoints=("a:0",), fee_sat=1_000))
    with pytest.raises(UtxoError):
        tracker.register(
            SpendIntent(
                intent_id="i2",
                outpoints=("z:0",),
                fee_sat=5_000,
                rbf=True,
                replaces="i1",
            )
        )


def test_replaces_without_rbf_flag_rejected():
    with pytest.raises(UtxoError):
        SpendIntent(intent_id="i2", outpoints=("a:0",), fee_sat=5_000, replaces="i1")


def test_double_replace_rejected():
    tracker = SpendTracker()
    tracker.register(SpendIntent(intent_id="i1", outpoints=("a:0",), fee_sat=1_000))
    tracker.register(
        SpendIntent(
            intent_id="i2", outpoints=("a:0",), fee_sat=2_000, rbf=True, replaces="i1"
        )
    )
    with pytest.raises(UtxoError):
        tracker.register(
            SpendIntent(
                intent_id="i3",
                outpoints=("a:0",),
                fee_sat=3_000,
                rbf=True,
                replaces="i1",
            )
        )


def test_replace_unknown_intent_rejected():
    tracker = SpendTracker()
    with pytest.raises(UtxoError):
        tracker.register(
            SpendIntent(
                intent_id="i2",
                outpoints=("a:0",),
                fee_sat=2_000,
                rbf=True,
                replaces="ghost",
            )
        )
