"""Tests for the Sovereign Crypto & Settlement Core (Phase-1 P0 slice).

Run:
    python -m pytest tests/test_sovereign_crypto_core.py -q
"""

from __future__ import annotations

import base64

import pytest

from korenet_infrastructure.sovereign_crypto_core import (
    AlgorithmClass,
    AssetClass,
    CryptoAgilityRegistry,
    CustodyDecisionType,
    CustodyPolicyEngine,
    CustodyPolicyRule,
    EnvelopeValidationError,
    FinalityError,
    HmacSha256Provider,
    HybridPolicy,
    HybridSigner,
    MovementKind,
    OperationEnvelope,
    OperationStatus,
    ProofReference,
    ProofType,
    ProviderNotWiredError,
    RailFamily,
    SignatureVerificationError,
    UnwiredProvider,
    default_registry,
)
from korenet_infrastructure.sovereign_crypto_core.finality import (
    FinalityRegistry,
    FinalityRule,
)


# ── envelope (#46) ──────────────────────────────────────────────────────
def _envelope() -> OperationEnvelope:
    return OperationEnvelope(
        operation="settle",
        uetr=OperationEnvelope.new_uetr("ZA"),
        idempotency_key="idem-123",
        correlation_id="corr-abc",
        payload={"amountMinor": 100, "currency": "ZAR"},
    )


def test_envelope_requires_idempotency_key():
    with pytest.raises(EnvelopeValidationError):
        OperationEnvelope(
            operation="settle",
            uetr=OperationEnvelope.new_uetr(),
            idempotency_key="",
            correlation_id="c",
        )


def test_envelope_rejects_bad_uetr():
    with pytest.raises(EnvelopeValidationError):
        OperationEnvelope(
            operation="settle",
            uetr="not-a-uetr",
            idempotency_key="i",
            correlation_id="c",
        )


def test_envelope_signing_bytes_are_deterministic_and_exclude_signatures():
    env = _envelope()
    before = env.signing_bytes()
    env.add_proof(ProofReference(ProofType.LEDGER_ANCHOR, "anchor-1"))
    after = env.signing_bytes()
    assert before == after  # proofs/signatures excluded from signing digest


def test_envelope_generated_uetr_is_36_alnum():
    u = OperationEnvelope.new_uetr("ZA")
    assert len(u) == 36 and u.isalnum()


# ── crypto agility (#34) ────────────────────────────────────────────────
def _registry_with_hmac() -> CryptoAgilityRegistry:
    reg = CryptoAgilityRegistry()
    reg.register(HmacSha256Provider(key_resolver=lambda kid: b"secret-" + kid.encode()))
    reg.register_unwired_pqc_slots()
    return reg


def test_hmac_sign_verify_roundtrip():
    reg = _registry_with_hmac()
    data = b"payload"
    sig = reg.sign("HMAC-SHA256", data, key_id="k1")
    assert reg.verify("HMAC-SHA256", data, sig, key_id="k1") is True


def test_hmac_verify_rejects_tamper():
    reg = _registry_with_hmac()
    sig = reg.sign("HMAC-SHA256", b"payload", key_id="k1")
    with pytest.raises(SignatureVerificationError):
        reg.verify("HMAC-SHA256", b"TAMPERED", sig, key_id="k1")


def test_unwired_pqc_slot_fails_closed_not_fabricated():
    reg = _registry_with_hmac()
    assert reg.available()["DILITHIUM-5"] == "UNWIRED"
    with pytest.raises(ProviderNotWiredError):
        reg.sign("DILITHIUM-5", b"x", key_id="k1")


def test_unknown_algorithm_fails_closed():
    reg = _registry_with_hmac()
    with pytest.raises(ProviderNotWiredError):
        reg.get("NOPE")


def test_hmac_provider_requires_key_resolver():
    with pytest.raises(ProviderNotWiredError):
        HmacSha256Provider(key_resolver=None)


# ── hybrid signature (#35) ──────────────────────────────────────────────
def test_hybrid_classical_only_verifies_under_classical_policy():
    reg = _registry_with_hmac()
    signer = HybridSigner(reg)
    data = b"high-value-artifact"
    env = signer.sign(
        data,
        signer_id="bryan",
        classical_algorithm="HMAC-SHA256",
        classical_key_id="k1",
    )
    assert signer.verify(data, env, policy=HybridPolicy(require_classical=True))


def test_hybrid_policy_requires_pqc_fails_when_only_classical():
    reg = _registry_with_hmac()
    signer = HybridSigner(reg)
    data = b"artifact"
    env = signer.sign(
        data,
        signer_id="bryan",
        classical_algorithm="HMAC-SHA256",
        classical_key_id="k1",
    )
    with pytest.raises(SignatureVerificationError):
        signer.verify(
            data,
            env,
            policy=HybridPolicy(require_classical=True, require_post_quantum=True),
        )


def test_hybrid_full_dual_verify_with_second_classical_provider_as_pqc_stand_in():
    # Wire a real second HMAC provider under a PQC-classed algorithm id so the
    # dual-verification path is exercised end to end without a mock signer.
    reg = _registry_with_hmac()

    class HmacAsPqc(HmacSha256Provider):
        algorithm = "HMAC-PQC-TEST"
        algorithm_class = AlgorithmClass.POST_QUANTUM

    reg.register(HmacAsPqc(key_resolver=lambda kid: b"pqc-" + kid.encode()))
    signer = HybridSigner(reg)
    data = b"artifact"
    env = signer.sign(
        data,
        signer_id="bryan",
        classical_algorithm="HMAC-SHA256",
        classical_key_id="k1",
        pqc_algorithm="HMAC-PQC-TEST",
        pqc_key_id="k2",
    )
    assert env.algorithm.startswith("HYBRID(")
    assert signer.verify(
        data,
        env,
        policy=HybridPolicy(require_classical=True, require_post_quantum=True),
    )


def test_hybrid_verify_rejects_tampered_data():
    reg = _registry_with_hmac()
    signer = HybridSigner(reg)
    env = signer.sign(
        b"artifact",
        signer_id="bryan",
        classical_algorithm="HMAC-SHA256",
        classical_key_id="k1",
    )
    with pytest.raises(SignatureVerificationError):
        signer.verify(b"TAMPERED", env, policy=HybridPolicy(require_classical=True))


# ── finality (#39) ──────────────────────────────────────────────────────
def test_default_registry_bitcoin_finality_depth():
    reg = default_registry()
    assert reg.status(RailFamily.BITCOIN, "BTC", "ANY", 0) == OperationStatus.PENDING
    assert (
        reg.status(RailFamily.BITCOIN, "BTC", "ANY", 3) == OperationStatus.PROVISIONAL
    )
    assert reg.is_final(RailFamily.BITCOIN, "BTC", "ANY", 6)


def test_rtgs_is_final_on_single_confirmation():
    reg = default_registry()
    assert reg.is_final(RailFamily.RTGS, "ZAR", "ZA-ZA", 1)


def test_finality_unknown_rail_fails_closed():
    reg = FinalityRegistry()
    with pytest.raises(FinalityError):
        reg.status(RailFamily.ETHEREUM, "ETH", "X", 100)


def test_finality_rule_rejects_inverted_thresholds():
    with pytest.raises(FinalityError):
        FinalityRule(RailFamily.BITCOIN, "BTC", "*", 6, 1)


# ── custody policy (#16) ────────────────────────────────────────────────
def _custody_engine() -> CustodyPolicyEngine:
    eng = CustodyPolicyEngine()
    # high-value stablecoin withdrawal: 3 signers + cooling + dual confirm
    eng.add_rule(
        CustodyPolicyRule(
            asset_class=AssetClass.STABLECOIN,
            min_minor_units=1_000_000_00,
            max_minor_units=None,
            jurisdictions=frozenset({"ZA"}),
            kinds=frozenset({MovementKind.VAULT_WITHDRAWAL}),
            required_signers=3,
            cooling_period_seconds=3600,
            dual_confirmation=True,
        )
    )
    # low-value stablecoin withdrawal: single signer
    eng.add_rule(
        CustodyPolicyRule(
            asset_class=AssetClass.STABLECOIN,
            min_minor_units=0,
            max_minor_units=1_000_000_00,
            jurisdictions=frozenset({"ZA"}),
            kinds=frozenset({MovementKind.VAULT_WITHDRAWAL}),
            required_signers=1,
        )
    )
    return eng


def test_custody_high_value_requires_quorum():
    d = _custody_engine().evaluate(
        asset_class=AssetClass.STABLECOIN,
        amount_minor=5_000_000_00,
        jurisdiction="ZA",
        kind=MovementKind.VAULT_WITHDRAWAL,
    )
    assert d.decision == CustodyDecisionType.ALLOW_WITH_APPROVALS
    assert d.required_signers == 3 and d.dual_confirmation


def test_custody_low_value_single_signer():
    d = _custody_engine().evaluate(
        asset_class=AssetClass.STABLECOIN,
        amount_minor=50_00,
        jurisdiction="ZA",
        kind=MovementKind.VAULT_WITHDRAWAL,
    )
    assert d.decision == CustodyDecisionType.ALLOW and d.required_signers == 1


def test_custody_no_rule_denies_fail_closed():
    d = _custody_engine().evaluate(
        asset_class=AssetClass.CRYPTO_NATIVE,
        amount_minor=100,
        jurisdiction="US",
        kind=MovementKind.MINT,
    )
    assert d.decision == CustodyDecisionType.DENY and not d.allowed


def test_custody_emergency_halt_blocks_everything():
    eng = _custody_engine()
    eng.emergency_halt = True
    d = eng.evaluate(
        asset_class=AssetClass.STABLECOIN,
        amount_minor=50_00,
        jurisdiction="ZA",
        kind=MovementKind.VAULT_WITHDRAWAL,
    )
    assert d.decision == CustodyDecisionType.DENY
    assert "emergency halt" in d.reason


def test_custody_negative_amount_denied():
    d = _custody_engine().evaluate(
        asset_class=AssetClass.STABLECOIN,
        amount_minor=-1,
        jurisdiction="ZA",
        kind=MovementKind.VAULT_WITHDRAWAL,
    )
    assert d.decision == CustodyDecisionType.DENY
