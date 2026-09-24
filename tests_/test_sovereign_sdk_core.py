"""Tests for the Wave 17 developer SDK (#45): the fail-closed Python client
that composes the sovereign_crypto_core primitives."""

from __future__ import annotations

import pytest

from korenet_infrastructure.sovereign_crypto_core import (
    DEFAULT_ALGORITHM,
    AssetClass,
    CustodyPolicyEngine,
    CustodyPolicyRule,
    EnvelopeValidationError,
    MovementKind,
    OperationEnvelope,
    OperationStatus,
    RailFamily,
    SignatureVerificationError,
    SovereignClient,
    SovereignClientError,
    SubmissionResult,
    new_hmac_client,
)

_KEY = b"shared-test-secret-0123456789abcd"


def _resolver(_key_id: str) -> bytes:
    return _KEY


def _allow_fiat() -> CustodyPolicyEngine:
    eng = CustodyPolicyEngine()
    eng.add_rule(
        CustodyPolicyRule(
            asset_class=AssetClass.FIAT,
            min_minor_units=0,
            max_minor_units=None,
            jurisdictions=frozenset(),
            kinds=frozenset(),
            required_signers=1,
        )
    )
    return eng


# --------------------------------------------------------------------------- #
# construction (fail-closed wiring)
# --------------------------------------------------------------------------- #


def test_construction_requires_backend():
    with pytest.raises(SovereignClientError):
        SovereignClient()


def test_construction_rejects_empty_signer_id():
    with pytest.raises(SovereignClientError):
        SovereignClient(key_resolver=_resolver, default_signer_id="")


def test_new_hmac_client_factory():
    client = new_hmac_client(_resolver)
    assert isinstance(client, SovereignClient)
    assert DEFAULT_ALGORITHM in client.registry.available()


# --------------------------------------------------------------------------- #
# build / sign / verify
# --------------------------------------------------------------------------- #


def test_build_operation_mints_uetr():
    client = new_hmac_client(_resolver)
    env = client.build_operation(
        "payment.execute",
        idempotency_key="idem-1",
        correlation_id="corr-1",
        payload={"amount": 100},
    )
    assert isinstance(env, OperationEnvelope)
    assert env.uetr and len(env.uetr) == 36
    assert env.status is OperationStatus.PENDING


def test_sign_then_verify_round_trip():
    client = new_hmac_client(_resolver)
    env = client.build_operation(
        "payment.execute", idempotency_key="idem-1", correlation_id="corr-1"
    )
    client.sign(env, key_id="k1")
    assert len(env.signatures) == 1
    assert env.signatures[0].algorithm == DEFAULT_ALGORITHM
    assert client.verify(env) is True


def test_sign_requires_key_id():
    client = new_hmac_client(_resolver)
    env = client.build_operation("op", idempotency_key="i", correlation_id="c")
    with pytest.raises(SovereignClientError):
        client.sign(env, key_id="")


def test_verify_no_signatures_fails_closed():
    client = new_hmac_client(_resolver)
    env = client.build_operation("op", idempotency_key="i", correlation_id="c")
    with pytest.raises(SovereignClientError):
        client.verify(env)


def test_verify_detects_tamper():
    client = new_hmac_client(_resolver)
    env = client.build_operation(
        "op", idempotency_key="i", correlation_id="c", payload={"amount": 100}
    )
    client.sign(env, key_id="k1")
    env.payload["amount"] = 999  # tamper after signing
    with pytest.raises(SignatureVerificationError):
        client.verify(env)


def test_cross_instance_verify_is_deterministic():
    signer = new_hmac_client(_resolver)
    verifier = new_hmac_client(_resolver)
    env = signer.build_operation(
        "op", idempotency_key="i", correlation_id="c", payload={"x": 1}
    )
    signer.sign(env, key_id="k1")
    # A second, independent client with the same key material verifies it.
    assert verifier.verify(env) is True


def test_wrong_key_fails_verification():
    signer = new_hmac_client(lambda _k: b"key-A-aaaaaaaaaaaaaaaaaaaaaaaaaa")
    verifier = new_hmac_client(lambda _k: b"key-B-bbbbbbbbbbbbbbbbbbbbbbbbbb")
    env = signer.build_operation("op", idempotency_key="i", correlation_id="c")
    signer.sign(env, key_id="k1")
    with pytest.raises(SignatureVerificationError):
        verifier.verify(env)


# --------------------------------------------------------------------------- #
# custody + finality
# --------------------------------------------------------------------------- #


def test_authorize_custody_allow_and_deny():
    client = new_hmac_client(_resolver, custody=_allow_fiat())
    allow = client.authorize_custody(
        asset_class=AssetClass.FIAT,
        amount_minor=1000,
        jurisdiction="ZA",
        kind=MovementKind.TREASURY_MOVEMENT,
    )
    assert allow.allowed is True
    # No rule for crypto-native -> fail-closed DENY.
    deny = client.authorize_custody(
        asset_class=AssetClass.CRYPTO_NATIVE,
        amount_minor=1000,
        jurisdiction="ZA",
        kind=MovementKind.BRIDGE_TRANSFER,
    )
    assert deny.allowed is False


def test_finality_status_and_is_final():
    client = new_hmac_client(_resolver)
    assert (
        client.finality_status(
            rail=RailFamily.RTGS, asset="USD", corridor="US", confirmations=1
        )
        is OperationStatus.FINAL
    )
    assert (
        client.is_final(
            rail=RailFamily.BITCOIN, asset="BTC", corridor="*", confirmations=3
        )
        is False
    )
    assert (
        client.is_final(
            rail=RailFamily.BITCOIN, asset="BTC", corridor="*", confirmations=6
        )
        is True
    )


# --------------------------------------------------------------------------- #
# golden one-call gate
# --------------------------------------------------------------------------- #


def test_prepare_submission_happy_path():
    client = new_hmac_client(_resolver, custody=_allow_fiat())
    result = client.prepare_submission(
        "payment.execute",
        idempotency_key="idem-1",
        correlation_id="corr-1",
        key_id="k1",
        asset_class=AssetClass.FIAT,
        amount_minor=5000,
        jurisdiction="ZA",
        kind=MovementKind.TREASURY_MOVEMENT,
        payload={"amount": 5000},
    )
    assert isinstance(result, SubmissionResult)
    assert result.verified is True
    assert result.custody_decision.allowed is True
    assert result.envelope.status is OperationStatus.AUTHORIZED
    assert result.signature.algorithm == DEFAULT_ALGORITHM
    # A freshly-built verifier confirms the produced envelope end to end.
    assert new_hmac_client(_resolver).verify(result.envelope) is True


def test_prepare_submission_denied_never_signs():
    # Default (empty) custody engine denies everything -> fail-closed abort.
    client = new_hmac_client(_resolver)
    with pytest.raises(SovereignClientError):
        client.prepare_submission(
            "payment.execute",
            idempotency_key="idem-1",
            correlation_id="corr-1",
            key_id="k1",
            asset_class=AssetClass.FIAT,
            amount_minor=5000,
            jurisdiction="ZA",
            kind=MovementKind.TREASURY_MOVEMENT,
        )


def test_prepare_submission_negative_amount_denied():
    client = new_hmac_client(_resolver, custody=_allow_fiat())
    with pytest.raises(SovereignClientError):
        client.prepare_submission(
            "op",
            idempotency_key="i",
            correlation_id="c",
            key_id="k1",
            asset_class=AssetClass.FIAT,
            amount_minor=-1,
            jurisdiction="ZA",
            kind=MovementKind.TREASURY_MOVEMENT,
        )


def test_submission_result_to_dict_shape():
    client = new_hmac_client(_resolver, custody=_allow_fiat())
    result = client.prepare_submission(
        "op",
        idempotency_key="i",
        correlation_id="c",
        key_id="k1",
        asset_class=AssetClass.FIAT,
        amount_minor=1,
        jurisdiction="ZA",
        kind=MovementKind.TREASURY_MOVEMENT,
    )
    d = result.to_dict()
    assert set(d) == {"envelope", "custodyDecision", "signature", "verified"}
    assert d["verified"] is True
    assert d["envelope"]["status"] == "AUTHORIZED"


# --------------------------------------------------------------------------- #
# receiving side: load / load_and_verify (rehydrate a serialized envelope)
# --------------------------------------------------------------------------- #


def test_load_and_verify_round_trip_across_the_wire():
    sender = new_hmac_client(_resolver, custody=_allow_fiat())
    result = sender.prepare_submission(
        "payment.execute",
        idempotency_key="idem-1",
        correlation_id="corr-1",
        key_id="k1",
        asset_class=AssetClass.FIAT,
        amount_minor=5000,
        jurisdiction="ZA",
        kind=MovementKind.TREASURY_MOVEMENT,
        payload={"amount": 5000},
    )
    # Serialize as a receiver would get it over the wire, then rehydrate + verify
    # on a fresh, independent client holding the same key material.
    wire = result.envelope.to_dict()
    receiver = new_hmac_client(_resolver)
    rehydrated = receiver.load_and_verify(wire)
    assert isinstance(rehydrated, OperationEnvelope)
    assert rehydrated.uetr == result.envelope.uetr
    assert rehydrated.status is OperationStatus.AUTHORIZED
    # Byte-faithful: the reconstructed signing digest matches the original.
    assert rehydrated.signing_bytes() == result.envelope.signing_bytes()


def test_load_and_verify_detects_wire_tamper():
    sender = new_hmac_client(_resolver, custody=_allow_fiat())
    result = sender.prepare_submission(
        "op",
        idempotency_key="i",
        correlation_id="c",
        key_id="k1",
        asset_class=AssetClass.FIAT,
        amount_minor=100,
        jurisdiction="ZA",
        kind=MovementKind.TREASURY_MOVEMENT,
        payload={"amount": 100},
    )
    wire = result.envelope.to_dict()
    wire["payload"]["amount"] = 999999  # tamper in transit
    receiver = new_hmac_client(_resolver)
    with pytest.raises(SignatureVerificationError):
        receiver.load_and_verify(wire)


def test_load_envelope_is_parse_only():
    client = new_hmac_client(_resolver)
    env = client.build_operation("op", idempotency_key="i", correlation_id="c")
    # An unsigned envelope parses fine (parse-only) ...
    parsed = client.load_envelope(env.to_dict())
    assert isinstance(parsed, OperationEnvelope)
    # ... but load_and_verify fails closed because it carries no signature.
    with pytest.raises(SovereignClientError):
        client.load_and_verify(env.to_dict())


def test_load_envelope_fail_closed_on_missing_field():
    client = new_hmac_client(_resolver)
    with pytest.raises(EnvelopeValidationError):
        client.load_envelope({"operation": "op", "status": "PENDING"})


def test_load_envelope_fail_closed_on_unknown_status():
    client = new_hmac_client(_resolver)
    env = client.build_operation("op", idempotency_key="i", correlation_id="c")
    wire = env.to_dict()
    wire["status"] = "NOT_A_REAL_STATUS"
    with pytest.raises(EnvelopeValidationError):
        client.load_envelope(wire)
