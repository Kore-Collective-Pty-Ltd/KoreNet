"""Tests for the KoreNet Certification Engine.

Covers honest verification semantics: a credential is VERIFIED only when it was
issued through the engine, its signature still matches the frozen issuance
payload, and it is not revoked. Tampering, revocation, unknown ids and a missing
signing key all yield truthful negative verdicts — never a false positive.

Pure, deterministic, offline.
"""

from __future__ import annotations

import os
import sys
from datetime import datetime, timedelta, timezone

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "services", "shared"))

import certification_engine as ce  # noqa: E402
from certification_engine import (  # noqa: E402
    CertificateExists,
    CertificationEngine,
    CertificationError,
    IssuanceError,
)


class _Clock:
    def __init__(self) -> None:
        self.now = datetime(2026, 7, 23, 9, 0, 0, tzinfo=timezone.utc)

    def __call__(self) -> datetime:
        self.now += timedelta(seconds=1)
        return self.now


def _engine(key: bytes = b"unit-test-signing-key") -> CertificationEngine:
    return CertificationEngine(
        signing_key=key, verify_base_url="https://korenet.verify", clock=_Clock()
    )


_RECIPIENT = {"name": "Bryan Maiden", "koreId": "abc123"}
_ISSUER = {
    "company": "KoreNet",
    "department": "Enterprise Compliance & Systems Architecture",
}
_CERT = {
    "title": "Rule-Based Compliance & Risk Control System Architecture",
    "level": "Advanced",
}


def _issue(e: CertificationEngine, cert_id="CERT-5787CA5E"):
    return e.issue(
        recipient=_RECIPIENT,
        issuer=_ISSUER,
        certification=_CERT,
        financial_metadata={
            "currency": "USD",
            "value": 0.00,
            "billingType": "INTERNAL_CERTIFICATION",
        },
        requested_by="Benjii Prime",
        certificate_id=cert_id,
    )


# --------------------------------------------------------------- issue + verify
def test_issue_then_verify_is_verified():
    e = _engine()
    rec = _issue(e)
    assert rec["certificateId"] == "CERT-5787CA5E"
    assert rec["verification"]["verifiable"] is True
    assert rec["verification"]["verificationUrl"] == (
        "https://korenet.verify/certificate/CERT-5787CA5E"
    )
    v = e.verify("CERT-5787CA5E")
    assert v["status"] == ce.VERIFIED
    assert v["verifiable"] is True


def test_verify_is_case_insensitive_on_id():
    e = _engine()
    _issue(e)
    assert e.verify("cert-5787ca5e")["status"] == ce.VERIFIED


def test_signature_is_hmac_sha256_and_present():
    e = _engine()
    rec = _issue(e)
    assert rec["verification"]["signatureAlg"] == "HMAC-SHA256"
    assert len(rec["verification"]["signature"]) == 64  # sha256 hex


# ----------------------------------------------------------------- fail-closed
def test_unknown_certificate_is_not_found():
    e = _engine()
    v = e.verify("CERT-DOESNOTEXIST")
    assert v["status"] == ce.NOT_FOUND
    assert v["verifiable"] is False


def test_issue_without_signing_key_refuses(monkeypatch):
    monkeypatch.delenv("KORECERT_SIGNING_KEY", raising=False)
    e = CertificationEngine(signing_key=None, clock=_Clock())
    assert e.can_sign is False
    with pytest.raises(IssuanceError):
        _issue(e)


def test_verify_without_key_is_unverifiable_not_false_positive(monkeypatch):
    monkeypatch.delenv("KORECERT_SIGNING_KEY", raising=False)
    # Issue with a key, then verify with a keyless engine sharing the store.
    signer = _engine()
    _issue(signer)
    keyless = CertificationEngine(
        signing_key=None, store=signer._store, clock=_Clock()  # noqa: SLF001
    )
    v = keyless.verify("CERT-5787CA5E")
    assert v["status"] == ce.UNVERIFIABLE
    assert v["verifiable"] is False


def test_missing_required_fields_raise():
    e = _engine()
    with pytest.raises(IssuanceError):
        e.issue(
            recipient={"name": "X"},
            issuer=_ISSUER,
            certification=_CERT,
            requested_by="op",
        )
    with pytest.raises(IssuanceError):
        e.issue(recipient=_RECIPIENT, issuer={}, certification=_CERT, requested_by="op")
    with pytest.raises(IssuanceError):
        e.issue(
            recipient=_RECIPIENT,
            issuer=_ISSUER,
            certification={"title": "x"},
            requested_by="op",
        )
    with pytest.raises(IssuanceError):
        e.issue(
            recipient=_RECIPIENT, issuer=_ISSUER, certification=_CERT, requested_by=""
        )


def test_duplicate_id_rejected():
    e = _engine()
    _issue(e)
    with pytest.raises(CertificateExists):
        _issue(e)


# ---------------------------------------------------------------- anti-tamper
def test_tampered_record_fails_verification():
    e = _engine()
    _issue(e)
    # Mutate the stored record's certification title -> signature no longer matches.
    rec = e._store.get("CERT-5787CA5E")  # noqa: SLF001
    rec.certification["title"] = "FORGED Elite Master Certification"
    e._store.put(rec)  # noqa: SLF001
    v = e.verify("CERT-5787CA5E")
    assert v["status"] == ce.TAMPERED
    assert v["verifiable"] is False


def test_forged_id_not_verified_even_with_same_engine():
    # Arbitrary id never issued -> not a false positive.
    e = _engine()
    assert e.verify("CERT-ABCDEF12")["status"] == ce.NOT_FOUND


# ----------------------------------------------------------------------- revoke
def test_revoke_flips_status_to_revoked():
    e = _engine()
    _issue(e)
    out = e.revoke("CERT-5787CA5E", reason="superseded", requested_by="compliance")
    assert out["status"] == ce.REVOKED
    assert e.verify("CERT-5787CA5E")["status"] == ce.REVOKED


def test_revoke_unknown_raises():
    e = _engine()
    with pytest.raises(CertificationError):
        e.revoke("CERT-NOPE1234", reason="x", requested_by="y")


def test_revoke_requires_reason_and_requestor():
    e = _engine()
    _issue(e)
    with pytest.raises(IssuanceError):
        e.revoke("CERT-5787CA5E", reason="", requested_by="op")


# ----------------------------------------------------------------- persistence
def test_file_store_round_trip(tmp_path):
    store_file = str(tmp_path / "certs.json")
    e1 = CertificationEngine(
        signing_key=b"k",
        store=ce._InMemoryStore(store_file),
        clock=_Clock(),  # noqa: SLF001
    )
    _issue(e1)
    # New engine, same file, same key -> record survives and still verifies.
    e2 = CertificationEngine(
        signing_key=b"k",
        store=ce._InMemoryStore(store_file),
        clock=_Clock(),  # noqa: SLF001
    )
    assert e2.verify("CERT-5787CA5E")["status"] == ce.VERIFIED


def test_generated_id_matches_pattern():
    e = _engine()
    rec = e.issue(
        recipient=_RECIPIENT, issuer=_ISSUER, certification=_CERT, requested_by="op"
    )
    assert ce._CERT_ID_RE.match(rec["certificateId"])  # noqa: SLF001


# ----------------------------------------------------------------- event emit
def test_issue_emits_event():
    events = []
    e = CertificationEngine(signing_key=b"k", clock=_Clock(), event_sink=events.append)
    _issue(e)
    assert any(
        ev["korenet_event"]["eventType"] == "certification.issued" for ev in events
    )
