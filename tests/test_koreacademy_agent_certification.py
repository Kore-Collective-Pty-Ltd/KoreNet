"""Tests for the Sovereign Agent Certification Authority (OmegaPrime W014)."""

import os
import sys

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "services", "koreacademy"))

from factory import agent_certification as ac  # noqa: E402

KEY = b"test-lick-key"


@pytest.fixture()
def authority(tmp_path):
    store = ac.CertificationStore(str(tmp_path))
    return ac.CertificationAuthority(store, KEY)


def _issue(authority, **over):
    kwargs = dict(
        agent="bryan-fury",
        level="PRACTITIONER",
        certifier="omegafinal-certification-authority",
        competency_score=72.0,
        evidence_refs=["evidence://w013-report/bryan-fury"],
        authority_reference="evidence-pack://omp-w014/bryan-fury",
    )
    kwargs.update(over)
    return authority.issue(**kwargs)


# --------------------------------------------------------------------------- #
# Issuance policy (fail-closed)                                                #
# --------------------------------------------------------------------------- #
def test_issue_happy_path(authority):
    rec = _issue(authority)
    assert rec["schema"] == ac.SCHEMA
    assert rec["status"] == "ACTIVE"
    assert rec["certificationId"].startswith("SAC-BRYAN-FURY-PRACTITIONER-")
    assert ac.verify_signature(KEY, rec)
    assert rec["history"][0]["action"] == "ISSUED"


def test_self_certification_rejected(authority):
    with pytest.raises(ac.CertificationError) as ei:
        _issue(authority, certifier="Bryan Fury")
    assert ei.value.code == "SELF_CERTIFICATION"


def test_below_floor_rejected(authority):
    with pytest.raises(ac.CertificationError) as ei:
        _issue(authority, level="MAISTER", competency_score=80.0)
    assert ei.value.code == "BELOW_FLOOR"


def test_missing_evidence_rejected(authority):
    with pytest.raises(ac.CertificationError) as ei:
        _issue(authority, evidence_refs=[])
    assert ei.value.code == "EVIDENCE_REQUIRED"


def test_missing_authority_ref_rejected(authority):
    with pytest.raises(ac.CertificationError) as ei:
        _issue(authority, authority_reference="  ")
    assert ei.value.code == "AUTHORITY_REF_REQUIRED"


def test_missing_score_rejected(authority):
    with pytest.raises(ac.CertificationError) as ei:
        _issue(authority, competency_score=None)
    assert ei.value.code == "SCORE_REQUIRED"


def test_duplicate_active_rejected(authority):
    _issue(authority)
    with pytest.raises(ac.CertificationError) as ei:
        _issue(authority)
    assert ei.value.code == "DUPLICATE_ACTIVE"
    assert ei.value.http_status == 409


def test_unknown_level_rejected(authority):
    with pytest.raises(ac.CertificationError) as ei:
        _issue(authority, level="GOLD")
    assert ei.value.code == "UNKNOWN_LEVEL"


# --------------------------------------------------------------------------- #
# Lifecycle                                                                   #
# --------------------------------------------------------------------------- #
def test_suspend_reactivate_revoke(authority):
    rec = _issue(authority)
    cid = rec["certificationId"]

    rec = authority.transition(cid, to_status="SUSPENDED", actor="board", reason="review")
    assert rec["status"] == "SUSPENDED"
    assert ac.verify_signature(KEY, rec)

    rec = authority.transition(cid, to_status="ACTIVE", actor="board")
    assert rec["status"] == "ACTIVE"

    rec = authority.transition(cid, to_status="REVOKED", actor="board", reason="fraud")
    assert rec["status"] == "REVOKED"
    assert len(rec["history"]) == 4

    with pytest.raises(ac.CertificationError) as ei:
        authority.transition(cid, to_status="ACTIVE", actor="board")
    assert ei.value.code in ("TERMINAL_STATE", "ILLEGAL_TRANSITION")


def test_illegal_transition_rejected(authority):
    rec = _issue(authority)
    authority.transition(rec["certificationId"], to_status="SUSPENDED", actor="x")
    with pytest.raises(ac.CertificationError) as ei:
        authority.transition(rec["certificationId"], to_status="PENDING", actor="x")
    assert ei.value.code == "ILLEGAL_TRANSITION"


def test_tamper_detected(authority):
    rec = _issue(authority)
    rec["level"] = "MAISTER"  # forged upgrade
    assert ac.verify_signature(KEY, rec) is False
    stored = authority.get(rec["certificationId"])
    assert stored["signatureValid"] is True  # store copy untampered


def test_persistence_roundtrip(authority, tmp_path):
    rec = _issue(authority)
    authority2 = ac.CertificationAuthority(
        ac.CertificationStore(str(tmp_path)), KEY
    )
    got = authority2.get(rec["certificationId"])
    assert got is not None and got["agent"] == "bryan-fury"
    assert got["signatureValid"] is True


# --------------------------------------------------------------------------- #
# HTTP endpoints                                                               #
# --------------------------------------------------------------------------- #
def _client(tmp_path, admin=True):
    flask = pytest.importorskip("flask")
    from factory_api import create_blueprint

    app = flask.Flask("agent_cert_test")
    app.register_blueprint(
        create_blueprint(
            current_email=lambda: "certifier@korenet.cloud",
            current_user=lambda: {"email": "certifier@korenet.cloud"},
            is_admin=lambda: admin,
            correlation_id=lambda: "test-corr",
            lick_key=KEY,
            credentials_for=lambda email: {},
            all_credentials=lambda: [],
            issue_credential=lambda *a: {},
            publish_event=None,
            data_dir=str(tmp_path),
            agents_dir=str(tmp_path),  # empty -> no manifests
        )
    )
    return app.test_client()


def test_endpoint_issue_and_verify(tmp_path):
    client = _client(tmp_path)
    resp = client.post(
        "/api/academy/agent-certifications",
        json={
            "agent": "hardkore-team",
            "level": "FOUNDATION",
            "competencyScore": 55.0,
            "evidenceRefs": ["evidence://test"],
            "authorityReference": "evidence-pack://test",
        },
    )
    assert resp.status_code == 201, resp.get_json()
    body = resp.get_json()
    assert body["status"] == "ACTIVE"
    assert body["signature"]

    cid = body["certificationId"]
    resp = client.get(f"/api/academy/agent-certifications/{cid}")
    assert resp.status_code == 200
    assert resp.get_json()["signatureValid"] is True

    resp = client.get("/api/academy/agent-certifications?agent=hardkore-team")
    assert resp.status_code == 200
    assert len(resp.get_json()["certifications"]) == 1


def test_endpoint_requires_admin(tmp_path):
    client = _client(tmp_path, admin=False)
    resp = client.post(
        "/api/academy/agent-certifications",
        json={
            "agent": "x",
            "level": "FOUNDATION",
            "competencyScore": 90,
            "evidenceRefs": ["e"],
            "authorityReference": "a",
        },
    )
    assert resp.status_code == 403


def test_endpoint_transition(tmp_path):
    client = _client(tmp_path)
    resp = client.post(
        "/api/academy/agent-certifications",
        json={
            "agent": "koremesh",
            "level": "FOUNDATION",
            "competencyScore": 60.0,
            "evidenceRefs": ["e"],
            "authorityReference": "a",
        },
    )
    cid = resp.get_json()["certificationId"]
    resp = client.post(
        f"/api/academy/agent-certifications/{cid}/transition",
        json={"toStatus": "SUSPENDED", "reason": "audit"},
    )
    assert resp.status_code == 200
    assert resp.get_json()["status"] == "SUSPENDED"


def test_endpoint_score_from_competency_report(tmp_path):
    """Score may be omitted — resolved from the W013 competency report."""
    client = _client(tmp_path)
    resp = client.post(
        "/api/academy/agent-certifications",
        json={
            "agent": "nonexistent-agent",
            "level": "FOUNDATION",
            "evidenceRefs": ["e"],
            "authorityReference": "a",
        },
    )
    # agent absent from report -> score None -> fail closed
    assert resp.status_code == 422
    assert resp.get_json()["error"] == "SCORE_REQUIRED"
