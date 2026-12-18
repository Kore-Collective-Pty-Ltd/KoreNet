"""Tests for the Phase-3 compliance / attestation sovereign-core modules.

Covers #28 Merkle reserve/solvency attestation, #30 compliance-proof
attachments, and #32 travel-rule message pack.
"""

from __future__ import annotations

import pytest

from korenet_infrastructure.sovereign_crypto_core import (
    ComplianceProof,
    ComplianceProofBundle,
    ComplianceProofError,
    LiabilityLeaf,
    MerkleReserveAttestor,
    Party,
    ProofKind,
    ReserveAttestationError,
    TravelRuleError,
    TravelRuleMessage,
    TravelRulePolicy,
    TravelRuleRegistry,
    VaspInfo,
)

# --------------------------------------------------------------------------- #
# #28 Merkle reserve / solvency attestation
# --------------------------------------------------------------------------- #


def _leaves():
    return [
        LiabilityLeaf("alice", 100_00),
        LiabilityLeaf("bob", 50_00),
        LiabilityLeaf("carol", 25_00),
    ]


def test_attestation_solvent():
    att = MerkleReserveAttestor()
    report = att.build(_leaves(), reserves_minor=200_00)
    assert report.total_liabilities_minor == 175_00
    assert report.solvent
    assert report.leaf_count == 3
    assert len(report.merkle_root) == 64


def test_attestation_insolvent():
    att = MerkleReserveAttestor()
    report = att.build(_leaves(), reserves_minor=100_00)
    assert not report.solvent


def test_inclusion_proof_verifies():
    att = MerkleReserveAttestor()
    report = att.build(_leaves(), reserves_minor=200_00)
    leaf = LiabilityLeaf("bob", 50_00)
    proof = att.inclusion_proof("bob")
    assert MerkleReserveAttestor.verify_inclusion(leaf, proof, report.merkle_root)


def test_inclusion_proof_wrong_balance_fails():
    att = MerkleReserveAttestor()
    report = att.build(_leaves(), reserves_minor=200_00)
    tampered = LiabilityLeaf("bob", 99_00)
    proof = att.inclusion_proof("bob")
    assert not MerkleReserveAttestor.verify_inclusion(
        tampered, proof, report.merkle_root
    )


def test_single_leaf_tree():
    att = MerkleReserveAttestor()
    report = att.build([LiabilityLeaf("solo", 10_00)], reserves_minor=10_00)
    proof = att.inclusion_proof("solo")
    assert MerkleReserveAttestor.verify_inclusion(
        LiabilityLeaf("solo", 10_00), proof, report.merkle_root
    )


def test_root_is_deterministic_regardless_of_input_order():
    a = MerkleReserveAttestor().build(_leaves(), 200_00)
    reordered = list(reversed(_leaves()))
    b = MerkleReserveAttestor().build(reordered, 200_00)
    assert a.merkle_root == b.merkle_root


def test_duplicate_account_rejected():
    att = MerkleReserveAttestor()
    with pytest.raises(ReserveAttestationError):
        att.build([LiabilityLeaf("x", 1), LiabilityLeaf("x", 2)], 100)


def test_empty_leaves_rejected():
    att = MerkleReserveAttestor()
    with pytest.raises(ReserveAttestationError):
        att.build([], 100)


def test_unknown_account_proof_rejected():
    att = MerkleReserveAttestor()
    att.build(_leaves(), 200_00)
    with pytest.raises(ReserveAttestationError):
        att.inclusion_proof("ghost")


def test_negative_balance_rejected():
    with pytest.raises(ReserveAttestationError):
        LiabilityLeaf("x", -1)


# --------------------------------------------------------------------------- #
# #30 Compliance-proof attachments
# --------------------------------------------------------------------------- #


def _proof(kind: ProofKind, expires=1000) -> ComplianceProof:
    return ComplianceProof(
        kind=kind,
        reference=f"ref-{kind.value}",
        digest="d" * 8,
        issued_at_epoch=0,
        expires_epoch=expires,
    )


def test_complete_valid_bundle():
    bundle = ComplianceProofBundle()
    bundle.attach(_proof(ProofKind.KYC))
    bundle.attach(_proof(ProofKind.SANCTIONS_SCREEN))
    verdict = bundle.validate(
        {ProofKind.KYC, ProofKind.SANCTIONS_SCREEN},
        now_epoch=100,
        verifier=lambda p: True,
    )
    assert verdict.complete
    assert verdict.valid


def test_missing_required_kind():
    bundle = ComplianceProofBundle()
    bundle.attach(_proof(ProofKind.KYC))
    verdict = bundle.validate(
        {ProofKind.KYC, ProofKind.SANCTIONS_SCREEN},
        now_epoch=100,
        verifier=lambda p: True,
    )
    assert not verdict.complete
    assert ProofKind.SANCTIONS_SCREEN in verdict.missing


def test_expired_proof_invalid():
    bundle = ComplianceProofBundle()
    bundle.attach(_proof(ProofKind.KYC, expires=50))
    verdict = bundle.validate({ProofKind.KYC}, now_epoch=100, verifier=lambda p: True)
    assert not verdict.valid
    assert ProofKind.KYC in verdict.expired


def test_verifier_false_invalid():
    bundle = ComplianceProofBundle()
    bundle.attach(_proof(ProofKind.KYC))
    verdict = bundle.validate({ProofKind.KYC}, now_epoch=100, verifier=lambda p: False)
    assert not verdict.valid
    assert ProofKind.KYC in verdict.invalid


def test_verifier_exception_fails_closed():
    def boom(p):
        raise RuntimeError("registry down")

    bundle = ComplianceProofBundle()
    bundle.attach(_proof(ProofKind.KYC))
    verdict = bundle.validate({ProofKind.KYC}, now_epoch=100, verifier=boom)
    assert not verdict.valid


def test_missing_verifier_rejected():
    bundle = ComplianceProofBundle()
    with pytest.raises(ComplianceProofError):
        bundle.validate({ProofKind.KYC}, now_epoch=100, verifier=None)  # type: ignore[arg-type]


def test_bad_expiry_rejected():
    with pytest.raises(ComplianceProofError):
        ComplianceProof(
            kind=ProofKind.KYC,
            reference="r",
            digest="d",
            issued_at_epoch=100,
            expires_epoch=100,
        )


# --------------------------------------------------------------------------- #
# #32 Travel-rule message pack
# --------------------------------------------------------------------------- #


def _vasp(vid="vaspA") -> VaspInfo:
    return VaspInfo(vasp_id=vid, name=f"{vid} Ltd", jurisdiction="ZA")


def _msg(
    mid="m1", uetr="U" * 36, amount=10_000, orig_acct="acctO"
) -> TravelRuleMessage:
    return TravelRuleMessage(
        message_id=mid,
        uetr=uetr,
        originator=Party(name="Sender", account=orig_acct, vasp=_vasp("vaspA")),
        beneficiary=Party(name="Receiver", account="acctB", vasp=_vasp("vaspB")),
        amount_minor=amount,
        currency="USD",
        created_at_epoch=100,
    )


def test_above_threshold_requires_and_validates():
    policy = TravelRulePolicy(threshold_minor=5_000)
    v = policy.validate(_msg(amount=10_000))
    assert v.required
    assert v.valid


def test_below_threshold_not_required_still_valid():
    policy = TravelRulePolicy(threshold_minor=50_000)
    v = policy.validate(_msg(amount=10_000))
    assert not v.required
    assert v.valid


def test_same_origin_beneficiary_account_invalid():
    policy = TravelRulePolicy(threshold_minor=5_000)
    msg = TravelRuleMessage(
        message_id="m",
        uetr="U" * 36,
        originator=Party("A", "same", _vasp("v1")),
        beneficiary=Party("B", "same", _vasp("v2")),
        amount_minor=10_000,
        currency="USD",
        created_at_epoch=100,
    )
    v = policy.validate(msg)
    assert not v.valid


def test_registry_submit_and_replay_protection():
    policy = TravelRulePolicy(threshold_minor=5_000)
    reg = TravelRuleRegistry(policy)
    reg.submit(_msg(mid="m1", uetr="U" * 36))
    # same message_id -> replay
    with pytest.raises(TravelRuleError):
        reg.submit(_msg(mid="m1", uetr="V" * 36))
    # same uetr -> replay
    with pytest.raises(TravelRuleError):
        reg.submit(_msg(mid="m2", uetr="U" * 36))


def test_registry_rejects_invalid_message():
    policy = TravelRulePolicy(threshold_minor=5_000)
    reg = TravelRuleRegistry(policy)
    bad = TravelRuleMessage(
        message_id="mbad",
        uetr="W" * 36,
        originator=Party("A", "same", _vasp("v1")),
        beneficiary=Party("B", "same", _vasp("v2")),
        amount_minor=10_000,
        currency="USD",
        created_at_epoch=100,
    )
    with pytest.raises(TravelRuleError):
        reg.submit(bad)


def test_incomplete_vasp_rejected_at_construction():
    with pytest.raises(TravelRuleError):
        VaspInfo(vasp_id="", name="x", jurisdiction="ZA")


def test_registry_get_returns_submitted():
    policy = TravelRulePolicy(threshold_minor=5_000)
    reg = TravelRuleRegistry(policy)
    reg.submit(_msg(mid="mX", uetr="X" * 36))
    assert reg.get("mX") is not None
    assert reg.get("nope") is None
