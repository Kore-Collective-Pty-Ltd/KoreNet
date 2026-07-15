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
    DelegatedSigningProvider,
    DriftBand,
    DriftGate,
    DriftProofError,
    DriftReport,
    DriftThresholds,
    Ed25519Provider,
    EnvelopeValidationError,
    FinalityError,
    HmacSha256Provider,
    HybridPolicy,
    HybridSigner,
    Inbox,
    LayerPairDiff,
    MovementKind,
    OperationEnvelope,
    OperationStatus,
    Outbox,
    OutboxInboxError,
    OutboxStatus,
    ProofReference,
    ProofType,
    ProviderNotWiredError,
    RailFamily,
    ReplayError,
    ReplayJournal,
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


# ── causation propagation + proof_id (control-plane hardening) ──────────
def test_root_envelope_has_no_causation_and_signing_bytes_stay_stable():
    env = _envelope()
    # A root operation carries no causation and must NOT include causationId in
    # its signing digest (byte-for-byte back-compat with pre-causation SDKs).
    assert env.causation_id == ""
    assert b"causationId" not in env.signing_bytes()
    assert env.to_dict()["causationId"] == ""


def test_derive_child_inherits_correlation_and_sets_causation():
    parent = _envelope()
    child = parent.derive_child("ledger-post", idempotency_key="idem-456")
    assert child.correlation_id == parent.correlation_id  # same chain
    assert child.causation_id == parent.idempotency_key  # provable parent
    assert len(child.uetr) == 36 and child.uetr.isalnum()  # fresh canonical UETR
    assert child.uetr != parent.uetr
    # Once causal, causationId IS folded into the signing digest.
    assert b"causationId" in child.signing_bytes()


def test_causation_changes_signing_digest_but_only_when_set():
    parent = _envelope()
    root_bytes = parent.signing_bytes()
    child = parent.derive_child("ledger-post", idempotency_key="idem-456")
    # Different causal context => different digest (chain is signed, not implicit).
    assert child.signing_bytes() != root_bytes


def test_proof_id_must_be_36_alnum_no_hyphens_or_fail_closed():
    good = OperationEnvelope.new_proof_id("KP")
    assert len(good) == 36 and good.isalnum()
    # Valid proof_id is accepted and surfaced in to_dict.
    ref = ProofReference(ProofType.CHAIN_TX, "0xdead", proof_id=good)
    assert ref.to_dict()["proofId"] == good
    # A hyphenated UUID (36 chars incl hyphens) is refused, never padded/stripped silently.
    with pytest.raises(EnvelopeValidationError):
        ProofReference(
            ProofType.CHAIN_TX,
            "0xdead",
            proof_id="123e4567-e89b-12d3-a456-426614174000",
        )


def test_proof_id_absent_is_omitted_from_serialization():
    ref = ProofReference(ProofType.LEDGER_ANCHOR, "anchor-1")
    assert "proofId" not in ref.to_dict()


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


# ── Ed25519 real asymmetric provider (#34) ──────────────────────────────
_ED25519_SEEDS = {
    "k1": bytes(range(32)),
    "k2": bytes(range(32, 64)),
}


def _ed25519_registry() -> CryptoAgilityRegistry:
    reg = CryptoAgilityRegistry()
    reg.register(Ed25519Provider(private_key_resolver=_ED25519_SEEDS.get))
    reg.register_unwired_pqc_slots()
    return reg


def test_ed25519_sign_verify_roundtrip():
    reg = _ed25519_registry()
    data = b"public-key-signed-artifact"
    sig = reg.sign("ED25519", data, key_id="k1")
    assert len(sig) == 64  # Ed25519 signatures are 64 bytes
    assert reg.verify("ED25519", data, sig, key_id="k1") is True


def test_ed25519_verify_rejects_tamper():
    reg = _ed25519_registry()
    sig = reg.sign("ED25519", b"payload", key_id="k1")
    with pytest.raises(SignatureVerificationError):
        reg.verify("ED25519", b"TAMPERED", sig, key_id="k1")


def test_ed25519_wrong_key_fails_verification():
    reg = _ed25519_registry()
    sig = reg.sign("ED25519", b"payload", key_id="k1")
    with pytest.raises(SignatureVerificationError):
        reg.verify("ED25519", b"payload", sig, key_id="k2")


def test_ed25519_verify_with_separate_public_resolver():
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    pub_raw = {
        kid: Ed25519PrivateKey.from_private_bytes(seed)
        .public_key()
        .public_bytes(
            encoding=serialization.Encoding.Raw,
            format=serialization.PublicFormat.Raw,
        )
        for kid, seed in _ED25519_SEEDS.items()
    }
    signer_reg = CryptoAgilityRegistry()
    signer_reg.register(Ed25519Provider(private_key_resolver=_ED25519_SEEDS.get))
    # A verifier that holds ONLY public keys (never the signing key).
    verifier_reg = CryptoAgilityRegistry()
    verifier_reg.register(Ed25519Provider(public_key_resolver=pub_raw.get))

    sig = signer_reg.sign("ED25519", b"cross-party", key_id="k1")
    assert verifier_reg.verify("ED25519", b"cross-party", sig, key_id="k1") is True


def test_ed25519_requires_at_least_one_resolver():
    with pytest.raises(ProviderNotWiredError):
        Ed25519Provider()


def test_ed25519_sign_without_private_resolver_fails_closed():
    reg = CryptoAgilityRegistry()
    reg.register(Ed25519Provider(public_key_resolver=lambda kid: bytes(32)))
    with pytest.raises(ProviderNotWiredError):
        reg.sign("ED25519", b"x", key_id="k1")


def test_ed25519_missing_key_material_fails_closed():
    reg = CryptoAgilityRegistry()
    reg.register(Ed25519Provider(private_key_resolver=lambda kid: None))
    with pytest.raises(ProviderNotWiredError):
        reg.sign("ED25519", b"x", key_id="absent")


def test_ed25519_as_hybrid_classical_component():
    reg = _ed25519_registry()
    signer = HybridSigner(reg)
    data = b"treasury-movement"
    env = signer.sign(
        data,
        signer_id="bryan",
        classical_algorithm="ED25519",
        classical_key_id="k1",
    )
    assert signer.verify(data, env, policy=HybridPolicy(require_classical=True))
    with pytest.raises(SignatureVerificationError):
        signer.verify(b"TAMPERED", env, policy=HybridPolicy(require_classical=True))


# ── Delegated HSM/PQC backend wiring (#34/#35) ──────────────────────────
class _FakePqcBackend:
    """Stand-in for an external HSM/PQC engine (e.g. liboqs / Managed HSM).

    Performs real, verifiable signing over injected key material so the
    delegation path is exercised end to end without a mock. NOT production
    crypto — it represents the shape of a real external backend.
    """

    def __init__(self, secret: bytes = b"pqc-hsm-secret") -> None:
        self._secret = secret

    def sign(self, data: bytes, *, key_id: str) -> bytes:
        import hashlib
        import hmac as _hmac

        return _hmac.new(self._secret + key_id.encode(), data, hashlib.sha512).digest()

    def verify(self, data: bytes, signature: bytes, *, key_id: str) -> bool:
        import hmac as _hmac

        return _hmac.compare_digest(self.sign(data, key_id=key_id), signature)


def test_delegated_backend_wires_pqc_slot_and_signs():
    reg = _ed25519_registry()
    assert reg.available()["DILITHIUM-5"] == "UNWIRED"

    reg.wire_pqc_backend("DILITHIUM-5", _FakePqcBackend())
    assert reg.available()["DILITHIUM-5"] == AlgorithmClass.POST_QUANTUM.value

    data = b"pqc-signed"
    sig = reg.sign("DILITHIUM-5", data, key_id="k1")
    assert reg.verify("DILITHIUM-5", data, sig, key_id="k1") is True
    with pytest.raises(SignatureVerificationError):
        reg.verify("DILITHIUM-5", b"TAMPERED", sig, key_id="k1")


def test_wire_pqc_backend_refuses_to_overwrite_real_provider():
    reg = _ed25519_registry()
    reg.wire_pqc_backend("DILITHIUM-5", _FakePqcBackend())
    with pytest.raises(ProviderNotWiredError):
        reg.wire_pqc_backend("DILITHIUM-5", _FakePqcBackend(b"other"))


def test_delegated_provider_requires_backend():
    with pytest.raises(ProviderNotWiredError):
        DelegatedSigningProvider("DILITHIUM-5", AlgorithmClass.POST_QUANTUM, None)


def test_delegated_provider_rejects_malformed_backend():
    class _NoVerify:
        def sign(self, data, *, key_id):  # noqa: ANN001, ARG002
            return b"x"

    with pytest.raises(ProviderNotWiredError):
        DelegatedSigningProvider(
            "DILITHIUM-5", AlgorithmClass.POST_QUANTUM, _NoVerify()
        )


def test_full_hybrid_dual_verify_ed25519_plus_delegated_pqc():
    reg = _ed25519_registry()
    reg.wire_pqc_backend("DILITHIUM-5", _FakePqcBackend())
    signer = HybridSigner(reg)
    data = b"cross-chain-mint"
    env = signer.sign(
        data,
        signer_id="bryan",
        classical_algorithm="ED25519",
        classical_key_id="k1",
        pqc_algorithm="DILITHIUM-5",
        pqc_key_id="k1",
    )
    assert env.algorithm.startswith("HYBRID(")
    assert signer.verify(
        data,
        env,
        policy=HybridPolicy(require_classical=True, require_post_quantum=True),
    )
    with pytest.raises(SignatureVerificationError):
        signer.verify(
            b"TAMPERED",
            env,
            policy=HybridPolicy(require_classical=True, require_post_quantum=True),
        )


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


# ── drift gate: watch/halt/sovereign settlement thresholds (#27) ────────
def _gate() -> DriftGate:
    return DriftGate(DriftThresholds(watch_at=10, halt_at=100, sovereign_at=1000))


def test_drift_thresholds_must_be_monotonic_ladder():
    with pytest.raises(DriftProofError):
        DriftThresholds(watch_at=100, halt_at=10, sovereign_at=1000)


def test_drift_thresholds_reject_non_positive():
    with pytest.raises(DriftProofError):
        DriftThresholds(watch_at=0, halt_at=10, sovereign_at=100)


def test_drift_gate_reconciled_allows_settlement():
    v = _gate().evaluate(0)
    assert v.band is DriftBand.OK
    assert v.allow_settlement is True and v.halted is False


def test_drift_gate_watch_band_still_allows_but_flags():
    v = _gate().evaluate(50)  # 10 <= 50 < 100
    assert v.band is DriftBand.WATCH
    assert v.allow_settlement is True and v.halted is False


def test_drift_gate_halt_band_blocks_settlement_fail_closed():
    v = _gate().evaluate(250)  # 100 <= 250 < 1000
    assert v.band is DriftBand.HALT
    assert v.allow_settlement is False and v.halted is True
    assert v.requires_sovereign_authority is False


def test_drift_gate_sovereign_band_requires_sovereign_authority():
    v = _gate().evaluate(5000)  # >= 1000
    assert v.band is DriftBand.SOVEREIGN
    assert v.allow_settlement is False and v.halted is True
    assert v.requires_sovereign_authority is True


def test_drift_gate_negative_score_fails_closed():
    with pytest.raises(DriftProofError):
        _gate().evaluate(-1)


def test_drift_gate_evaluates_a_drift_report_and_carries_context():
    report = DriftReport(layer_a="SETTLEMENT", layer_b="ACCOUNTING", currency="ZAR")
    report.diffs.append(
        LayerPairDiff(
            account="acct-1",
            layer_a="SETTLEMENT",
            layer_b="ACCOUNTING",
            amount_a=300,
            amount_b=0,
        )
    )
    v = _gate().evaluate(report)  # drift_score == 300 => HALT
    assert v.score == 300 and v.band is DriftBand.HALT
    assert v.currency == "ZAR" and v.layer_a == "SETTLEMENT"
    d = v.to_dict()
    assert d["allowSettlement"] is False and d["band"] == "HALT"


def test_drift_gate_strict_ladder_halts_on_any_drift():
    strict = DriftGate(DriftThresholds.strict())
    assert strict.evaluate(0).band is DriftBand.OK
    assert strict.evaluate(1).band is DriftBand.HALT


# ── replay / resync journal (controlled, idempotent, fail-closed) ───────
def _op(status: OperationStatus, *, idem: str = "idem-1") -> OperationEnvelope:
    return OperationEnvelope(
        operation="settle",
        uetr=OperationEnvelope.new_uetr("ZA"),
        idempotency_key=idem,
        correlation_id="corr-1",
        causation_id="parent-idem",
        status=status,
        payload={"amountMinor": 100, "currency": "ZAR"},
    )


def test_replay_journal_records_and_marks_first_state():
    j = ReplayJournal()
    m = j.record(_op(OperationStatus.PENDING))
    assert m.duplicate is False and m.seq == 0
    assert m.correlation_id == "corr-1" and m.causation_id == "parent-idem"
    assert j.verify() is True


def test_replay_journal_suppresses_exact_duplicate_no_new_event():
    j = ReplayJournal()
    j.record(_op(OperationStatus.PENDING))
    dup = j.record(_op(OperationStatus.PENDING))  # same (idem, status)
    assert dup.duplicate is True
    assert len(j.log.events()) == 1  # no second event appended


def test_replay_journal_allows_forward_status_progression():
    j = ReplayJournal()
    j.record(_op(OperationStatus.PENDING))
    j.record(_op(OperationStatus.AUTHORIZED))
    j.record(_op(OperationStatus.SUBMITTED))
    final = j.record(_op(OperationStatus.FINAL))
    assert final.terminal is True
    assert len(j.log.events()) == 4
    assert j.verify() is True


def test_replay_journal_refuses_reopen_after_terminal_no_double_spend():
    j = ReplayJournal()
    j.record(_op(OperationStatus.PENDING))
    j.record(_op(OperationStatus.FINAL))
    assert j.is_replayable("idem-1") is False
    # Re-recording an already-seen PENDING is a safe idempotent replay (suppressed).
    assert j.record(_op(OperationStatus.PENDING)).duplicate is True
    # But a NEW money-moving transition after terminal is a double-spend: refuse.
    with pytest.raises(ReplayError):
        j.record(_op(OperationStatus.SUBMITTED))


def test_replay_journal_allows_compensation_after_terminal():
    j = ReplayJournal()
    j.record(_op(OperationStatus.FINAL))
    comp = j.record(_op(OperationStatus.COMPENSATED))  # forward-only compensation
    assert comp.status is OperationStatus.COMPENSATED and comp.terminal is True


def test_replay_journal_resync_and_replayability():
    j = ReplayJournal()
    assert j.is_replayable("unknown") is True  # unknown keys are drivable
    j.record(_op(OperationStatus.AUTHORIZED))
    assert j.is_replayable("idem-1") is True  # not terminal yet
    m = j.resync("idem-1")
    assert m is not None and m.status is OperationStatus.AUTHORIZED


def test_replay_journal_rejects_non_envelope():
    with pytest.raises(ReplayError):
        ReplayJournal().record({"not": "an-envelope"})


# ── outbox / inbox: at-least-once delivery, exactly-once effect ──────
def test_outbox_enqueue_is_idempotent_on_message_id():
    ob = Outbox()
    r1 = ob.enqueue("m1", "settlement-channel", "corr-1", {"a": 1})
    r2 = ob.enqueue("m1", "settlement-channel", "corr-1", {"a": 999})
    assert r1 is r2  # duplicate enqueue suppressed
    assert len(ob.pending()) == 1
    assert r1.payload == {"a": 1}  # first write wins; no silent overwrite


def test_outbox_requires_core_fields_fail_closed():
    ob = Outbox()
    with pytest.raises(OutboxInboxError):
        ob.enqueue("", "t", "c")
    with pytest.raises(OutboxInboxError):
        ob.enqueue("m", "", "c")
    with pytest.raises(OutboxInboxError):
        ob.enqueue("m", "t", "")


def test_outbox_dispatch_confirms_and_clears_pending():
    ob = Outbox()
    ob.enqueue("m1", "ledger-channel", "corr-1")
    rec = ob.mark_dispatched("m1")
    assert rec.status is OutboxStatus.DISPATCHED
    assert ob.pending() == []


def test_outbox_bounded_retries_then_dead_letters():
    ob = Outbox(max_attempts=3)
    ob.enqueue("m1", "rail-channel", "corr-1")
    ob.mark_failed("m1", "timeout")
    ob.mark_failed("m1", "timeout")
    assert ob.get("m1").status is OutboxStatus.PENDING  # still retryable
    ob.mark_failed("m1", "timeout")  # budget exhausted
    dead = ob.dead_letters()
    assert len(dead) == 1 and dead[0].message_id == "m1"
    assert ob.pending() == []  # not silently retried forever


def test_outbox_dead_letter_cannot_be_dispatched():
    ob = Outbox(max_attempts=1)
    ob.enqueue("m1", "rail-channel", "corr-1")
    ob.mark_failed("m1", "hard-error")  # -> FAILED
    with pytest.raises(OutboxInboxError):
        ob.mark_dispatched("m1")


def test_outbox_late_failure_after_dispatch_is_ignored():
    ob = Outbox()
    ob.enqueue("m1", "rail-channel", "corr-1")
    ob.mark_dispatched("m1")
    rec = ob.mark_failed("m1", "late")  # publish already confirmed
    assert rec.status is OutboxStatus.DISPATCHED


def test_inbox_dedupes_for_exactly_once_effect():
    ib = Inbox()
    assert ib.mark_processed("evt-1", "corr-1") is True  # first delivery
    assert ib.mark_processed("evt-1", "corr-1") is False  # redelivery -> skip
    assert ib.already_processed("evt-1") is True
    assert ib.already_processed("evt-2") is False


def test_inbox_requires_core_fields_fail_closed():
    ib = Inbox()
    with pytest.raises(OutboxInboxError):
        ib.mark_processed("", "c")
    with pytest.raises(OutboxInboxError):
        ib.mark_processed("m", "")


# ── envelope receiving-side from_dict (#46) ─────────────────────────────
def test_envelope_from_dict_round_trip_is_byte_faithful():
    reg = CryptoAgilityRegistry()
    reg.register(HmacSha256Provider(lambda _k: b"round-trip-key"))
    signer = HybridSigner(reg)
    env = _envelope()
    env.add_proof(
        ProofReference(
            ProofType.LEDGER_ANCHOR, "anchor-ref-1", verifier="lick", verified=True
        )
    )
    env.add_signature(
        signer.sign(
            env.signing_bytes(),
            signer_id="s1",
            classical_algorithm="HMAC-SHA256",
            classical_key_id="k1",
        )
    )
    clone = OperationEnvelope.from_dict(env.to_dict())
    # Faithful: identical serialization and identical signing digest.
    assert clone.to_dict() == env.to_dict()
    assert clone.signing_bytes() == env.signing_bytes()
    assert clone.proofs[0].reference == "anchor-ref-1"
    # The rehydrated signature still verifies against the rebuilt digest.
    assert signer.verify(
        clone.signing_bytes(), clone.signatures[0], policy=HybridPolicy()
    )


def test_envelope_from_dict_restores_hybrid_signature_component():
    env = _envelope()
    wire = env.to_dict()
    wire["signatures"] = [
        {
            "algorithm": "HYBRID(HMAC-SHA256+DILITHIUM-5)",
            "signerId": "s1",
            "signature": "AAA=",
            "keyId": "k1",
            "signedAt": "2026-01-01T00:00:00+00:00",
            "hybridComponent": {
                "algorithm": "DILITHIUM-5",
                "signerId": "s1",
                "signature": "BBB=",
                "keyId": "pq1",
                "signedAt": "2026-01-01T00:00:00+00:00",
            },
        }
    ]
    clone = OperationEnvelope.from_dict(wire)
    assert clone.signatures[0].hybrid_component is not None
    assert clone.signatures[0].hybrid_component.algorithm == "DILITHIUM-5"
    # Nested component re-serializes identically.
    assert clone.to_dict()["signatures"][0] == wire["signatures"][0]


def test_proof_reference_round_trip():
    p = ProofReference(ProofType.CHAIN_TX, "0xabc", verifier="node", verified=True)
    assert ProofReference.from_dict(p.to_dict()) == p


def test_proof_reference_unknown_type_fails_closed():
    with pytest.raises(EnvelopeValidationError):
        ProofReference.from_dict({"proofType": "NOPE", "reference": "x"})


def test_envelope_from_dict_missing_field_fails_closed():
    with pytest.raises(EnvelopeValidationError):
        OperationEnvelope.from_dict({"operation": "x", "status": "PENDING"})


def test_envelope_from_dict_unknown_status_fails_closed():
    env = _envelope()
    wire = env.to_dict()
    wire["status"] = "NOT_A_STATUS"
    with pytest.raises(EnvelopeValidationError):
        OperationEnvelope.from_dict(wire)
