"""Tests for the KoreID Self-Sovereign Identity layer (koreid_ssi).

Covers the ``did:kore`` DID registry and W3C Verifiable Credential lifecycle:
registration, resolution, key rotation, deactivation, issuance, verification,
tamper detection, revocation, expiry, and fail-closed guards (kill-switch,
missing HMAC key, unknown/inactive issuer & subject).

Backed by the dev-volatile file store so the suite runs without PostgreSQL.
"""

from __future__ import annotations

import os

# The koreid_ssi module binds ScaffoldStore singletons at import time; enable the
# dev-volatile file backend and provide a LICK key BEFORE importing it.
os.environ.pop("KORENET_PG_CONNECTION_STRING", None)
os.environ["KORENET_DEV_VOLATILE"] = "1"
os.environ.setdefault("LICK_HMAC_KEY", "test-lick-key-0123456789abcdef")

from datetime import datetime, timedelta, timezone  # noqa: E402

import pytest  # noqa: E402

from korenet_infrastructure.sovereign._evidence import (  # noqa: E402
    SovereignEvidenceError,
)
from korenet_infrastructure.sovereign.koreid_ssi import (  # noqa: E402
    KILL_SWITCH_CODE,
    PROOF_TYPE,
    KoreSSIError,
    KoreSSIService,
)

_KEY = "test-lick-key-0123456789abcdef"


@pytest.fixture
def svc(tmp_path, monkeypatch) -> KoreSSIService:
    """A KoreSSIService backed by a fresh, isolated file store + evidence dir."""
    monkeypatch.setenv("KORENET_SCAFFOLD_DATA_DIR", str(tmp_path / "scaffold"))
    monkeypatch.setenv("KORENET_SOVEREIGN_EVIDENCE_DIR", str(tmp_path / "evidence"))
    monkeypatch.setenv("KORENET_DEV_VOLATILE", "1")
    monkeypatch.delenv("KORENET_PG_CONNECTION_STRING", raising=False)
    return KoreSSIService(hmac_key=_KEY, env=dict(os.environ))


def _did(svc: KoreSSIService, name: str):
    ident = svc._identity.issue_identity(name)
    return svc.register_did(ident.identity_id), ident


# ── DID registry ───────────────────────────────────────────────────────


def test_register_and_resolve_did(svc):
    doc, ident = _did(svc, "Entity Alpha")
    assert doc.did.startswith("did:kore:")
    assert doc.kore_id == ident.identity_id
    assert doc.status == "active"
    assert doc.lick_signature_hex  # sealed

    resolved = svc.resolve_did(doc.did)
    assert resolved is not None
    assert resolved["id"] == doc.did
    assert resolved["koreId"] == ident.identity_id
    assert resolved["@context"][0] == "https://www.w3.org/ns/did/v1"
    assert len(resolved["verificationMethod"]) == 1
    assert resolved["assertionMethod"] == [f"{doc.did}#lick-key-1"]


def test_did_is_deterministic_for_koreid(svc):
    ident = svc._identity.issue_identity("Entity Beta")
    d1 = svc._did_for(ident.identity_id)
    d2 = svc._did_for(ident.identity_id)
    assert d1 == d2


def test_register_did_requires_existing_koreid(svc):
    with pytest.raises(KoreSSIError):
        svc.register_did("NON-EXISTENT-KOREID")


def test_register_did_rejects_inactive_koreid(svc):
    ident = svc._identity.issue_identity("Entity Gamma")
    svc._identity.revoke_identity(ident.identity_id)
    with pytest.raises(KoreSSIError):
        svc.register_did(ident.identity_id)


def test_register_did_duplicate_rejected(svc):
    doc, ident = _did(svc, "Entity Delta")
    with pytest.raises(KoreSSIError):
        svc.register_did(ident.identity_id)


def test_resolve_unknown_did_returns_none(svc):
    assert svc.resolve_did("did:kore:deadbeef") is None


def test_rotate_key_adds_and_promotes(svc):
    doc, _ = _did(svc, "Entity Epsilon")
    rotated = svc.rotate_key(doc.did)
    assert len(rotated.verification_methods) == 2
    head = f"{doc.did}#lick-key-2"
    assert rotated.assertion_method[0] == head
    assert rotated.authentication[0] == head
    # prior key retained for historical proofs
    assert f"{doc.did}#lick-key-1" in rotated.assertion_method
    assert rotated.updated >= doc.created


def test_rotate_key_unknown_did(svc):
    with pytest.raises(KoreSSIError):
        svc.rotate_key("did:kore:deadbeef")


def test_deactivate_did(svc):
    doc, _ = _did(svc, "Entity Zeta")
    out = svc.deactivate_did(doc.did)
    assert out["ok"] is True
    assert svc.resolve_did(doc.did)["status"] == "deactivated"


def test_deactivate_unknown_did(svc):
    out = svc.deactivate_did("did:kore:deadbeef")
    assert out["ok"] is False


def test_rotate_key_on_deactivated_did_fails_closed(svc):
    doc, _ = _did(svc, "Entity Eta")
    svc.deactivate_did(doc.did)
    with pytest.raises(KoreSSIError):
        svc.rotate_key(doc.did)


# ── Verifiable Credentials ───────────────────────────────────────────────


def test_issue_and_verify_credential(svc):
    issuer, _ = _did(svc, "Issuer Org")
    subject, _ = _did(svc, "Holder Person")
    vc = svc.issue_credential(
        issuer_did=issuer.did,
        subject_did=subject.did,
        credential_type="KYCVerifiedCredential",
        claims={"kycLevel": "enhanced", "jurisdiction": "ZA"},
    )
    assert vc.credential_id.startswith("urn:kore:vc:")
    assert vc.proof_value

    doc = vc.to_w3c()
    assert doc["type"] == ["VerifiableCredential", "KYCVerifiedCredential"]
    assert doc["credentialSubject"]["id"] == subject.did
    assert doc["proof"]["type"] == PROOF_TYPE

    result = svc.verify_credential(doc)
    assert result.verified is True
    assert result.reason == "VERIFIED"
    assert all(result.checks.values())


def test_verify_is_idempotent(svc):
    issuer, _ = _did(svc, "Issuer B")
    subject, _ = _did(svc, "Holder B")
    vc = svc.issue_credential(
        issuer.did, subject.did, "MemberCredential", {"tier": "gold"}
    )
    doc = vc.to_w3c()
    assert svc.verify_credential(doc).verified is True
    assert svc.verify_credential(doc).verified is True


def test_issue_requires_active_issuer(svc):
    subject, _ = _did(svc, "Holder C")
    with pytest.raises(KoreSSIError):
        svc.issue_credential("did:kore:unknownissuer", subject.did, "X", {})


def test_issue_requires_active_subject(svc):
    issuer, _ = _did(svc, "Issuer D")
    with pytest.raises(KoreSSIError):
        svc.issue_credential(issuer.did, "did:kore:unknownsubject", "X", {})


def test_issue_rejects_deactivated_issuer(svc):
    issuer, _ = _did(svc, "Issuer E")
    subject, _ = _did(svc, "Holder E")
    svc.deactivate_did(issuer.did)
    with pytest.raises(KoreSSIError):
        svc.issue_credential(issuer.did, subject.did, "X", {})


def test_verify_detects_claim_tamper(svc):
    issuer, _ = _did(svc, "Issuer F")
    subject, _ = _did(svc, "Holder F")
    vc = svc.issue_credential(
        issuer.did, subject.did, "BalanceAttestation", {"score": 700}
    )
    doc = vc.to_w3c()
    doc["credentialSubject"]["score"] = 999  # tamper
    result = svc.verify_credential(doc)
    assert result.verified is False
    assert result.checks["proof"] is False


def test_verify_detects_issuer_swap(svc):
    issuer, _ = _did(svc, "Issuer G")
    other, _ = _did(svc, "Issuer G2")
    subject, _ = _did(svc, "Holder G")
    vc = svc.issue_credential(issuer.did, subject.did, "Cred", {"a": 1})
    doc = vc.to_w3c()
    doc["issuer"] = other.did  # swap issuer, proof no longer matches
    result = svc.verify_credential(doc)
    assert result.verified is False
    assert result.checks["proof"] is False


def test_verify_malformed_credential(svc):
    result = svc.verify_credential({"id": "", "issuer": ""})
    assert result.verified is False
    assert result.reason == "MALFORMED_CREDENTIAL"


def test_revoke_credential_then_verify_fails(svc):
    issuer, _ = _did(svc, "Issuer H")
    subject, _ = _did(svc, "Holder H")
    vc = svc.issue_credential(issuer.did, subject.did, "Cred", {"a": 1})
    doc = vc.to_w3c()
    assert svc.verify_credential(doc).verified is True

    out = svc.revoke_credential(vc.credential_id, reason="compromised")
    assert out["ok"] is True

    result = svc.verify_credential(doc)
    assert result.verified is False
    assert result.checks["not_revoked"] is False


def test_revoke_unknown_credential(svc):
    out = svc.revoke_credential("urn:kore:vc:does-not-exist")
    assert out["ok"] is False


def test_expired_credential_fails_verification(svc):
    issuer, _ = _did(svc, "Issuer I")
    subject, _ = _did(svc, "Holder I")
    vc = svc.issue_credential(
        issuer.did, subject.did, "TempCred", {"a": 1}, ttl_seconds=3600
    )
    doc = vc.to_w3c()
    assert svc.verify_credential(doc).verified is True

    # Advance the service clock past validUntil.
    future = datetime.now(timezone.utc) + timedelta(hours=2)
    svc._now = lambda: future  # type: ignore[assignment]
    result = svc.verify_credential(doc)
    assert result.verified is False
    assert result.checks["not_expired"] is False


def test_get_credential(svc):
    issuer, _ = _did(svc, "Issuer J")
    subject, _ = _did(svc, "Holder J")
    vc = svc.issue_credential(issuer.did, subject.did, "Cred", {"x": "y"})
    fetched = svc.get_credential(vc.credential_id)
    assert fetched is not None
    assert fetched["id"] == vc.credential_id
    assert svc.get_credential("urn:kore:vc:missing") is None


# ── Fail-closed guards ───────────────────────────────────────────────────


def test_kill_switch_blocks_operations(tmp_path, monkeypatch):
    monkeypatch.setenv("KORENET_SCAFFOLD_DATA_DIR", str(tmp_path / "scaffold"))
    monkeypatch.setenv("KORENET_SOVEREIGN_EVIDENCE_DIR", str(tmp_path / "evidence"))
    monkeypatch.setenv("KORENET_DEV_VOLATILE", "1")
    env = dict(os.environ)
    env["KOREID_KILL_SWITCH"] = KILL_SWITCH_CODE
    killed = KoreSSIService(hmac_key=_KEY, env=env)
    with pytest.raises(SovereignEvidenceError):
        killed.register_did("anything")
    with pytest.raises(SovereignEvidenceError):
        killed.resolve_did("did:kore:x")
    with pytest.raises(SovereignEvidenceError):
        killed.verify_credential({"id": "x"})


def test_missing_hmac_key_fails_closed(tmp_path, monkeypatch):
    monkeypatch.setenv("KORENET_SCAFFOLD_DATA_DIR", str(tmp_path / "scaffold"))
    monkeypatch.setenv("KORENET_SOVEREIGN_EVIDENCE_DIR", str(tmp_path / "evidence"))
    monkeypatch.setenv("KORENET_DEV_VOLATILE", "1")
    env = {k: v for k, v in os.environ.items() if k not in ("LICK_HMAC_KEY",)}
    env.pop("LICK_HMAC_KEY", None)
    with pytest.raises(SovereignEvidenceError):
        KoreSSIService(env=env)
