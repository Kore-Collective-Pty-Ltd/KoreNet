"""Tests for the VectorMesh ingest envelope contract + fail-closed KoreID gate."""

from __future__ import annotations

import os
import sys
import uuid
from datetime import datetime, timezone

import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "services", "shared"))

import vectormesh as vm  # noqa: E402
import vectormesh_ingest as vmi  # noqa: E402
from benjii_eventbus import build_event_bus  # noqa: E402


def _content_body(body: str) -> dict:
    import hashlib

    return {
        "contentType": "text/markdown",
        "title": "Operational note",
        "body": body,
        "json": None,
        "blobUri": None,
        "sha256": hashlib.sha256(body.encode()).hexdigest(),
    }


def _envelope(
    *, valid=True, training_allowed=True, body="This is the ingested text.", **over
) -> dict:
    env = {
        "schemaVersion": "1.0",
        "blobId": "blob-20260709-001",
        "correlationId": str(uuid.uuid4()),
        "causationId": None,
        "tenantId": "korenet-prod",
        "source": {
            "system": "desktop-orchestrator",
            "agentId": str(uuid.uuid4()),
            "workspace": "korenet-repo",
            "uri": "azure://container/path/file.md",
            "ingestedAt": "2026-07-09T12:00:00Z",
        },
        "koreId": {
            "id": "koreid:agent:benjii-prime",
            "valid": valid,
            "issuer": "KoreID",
            "subject": "Benjii Prime",
            "attestationHash": "sha256:abc",
        },
        "classification": {
            "domain": "audit",
            "dataClass": "internal",
            "trainingAllowed": training_allowed,
            "pii": False,
            "sovereigntyTier": "quantum-sovereign",
        },
        "content": _content_body(body),
        "audit": {
            "lickSignature": "sig",
            "lickTimestamp": "2026-07-09T12:00:01Z",
            "lickNonce": "nonce",
            "decisionEnvelopeId": None,
            "koreChainAnchor": None,
        },
        "tags": ["benjii-prime", "vectormesh", "ingest"],
        "retention": {"policy": "default", "expiresAt": None},
    }
    env.update(over)
    return env


def _ingestor(**kw):
    mesh = vm.VectorMesh()
    bus = build_event_bus(force_in_memory=True)
    return vmi.VectorMeshIngestor(mesh, bus, **kw), bus


# ------------------------------------------------------------------ parsing


def test_parse_valid_envelope_roundtrips():
    env = vmi.parse_envelope(_envelope())
    assert env.schema_version == "1.0"
    assert env.kore_id.valid is True
    assert env.classification.domain == "audit"
    assert env.source.ingested_at == datetime(2026, 7, 9, 12, 0, 0, tzinfo=timezone.utc)
    # round-trips through to_dict without losing required fields
    d = env.to_dict()
    assert d["blobId"] == "blob-20260709-001"
    assert d["classification"]["trainingAllowed"] is True


def test_parse_rejects_bad_schema_version():
    with pytest.raises(vmi.IngestValidationError):
        vmi.parse_envelope(_envelope(schemaVersion="2.0"))


def test_parse_rejects_unknown_enum():
    bad = _envelope()
    bad["classification"]["domain"] = "weapons"
    with pytest.raises(vmi.IngestValidationError) as ei:
        vmi.parse_envelope(bad)
    assert any("domain" in e for e in ei.value.errors)


def test_parse_rejects_non_uuid_correlation():
    with pytest.raises(vmi.IngestValidationError):
        vmi.parse_envelope(_envelope(correlationId="not-a-uuid"))


def test_parse_requires_boolean_valid():
    bad = _envelope()
    bad["koreId"]["valid"] = "true"  # string, not bool
    with pytest.raises(vmi.IngestValidationError):
        vmi.parse_envelope(bad)


# ------------------------------------------------------------------ blob layout


def test_blob_path_verified_and_quarantine():
    env = vmi.parse_envelope(_envelope())
    assert (
        vmi.blob_path(env, quarantined=False)
        == "/korenet-prod/audit/2026/07/09/blob-20260709-001.json"
    )
    assert (
        vmi.blob_path(env, quarantined=True)
        == "/quarantine/korenet-prod/2026/07/09/blob-20260709-001.json"
    )


# ------------------------------------------------------------------ gate: accept


def test_ingest_accepts_valid_koreid_and_training():
    ing, bus = _ingestor()
    res = ing.ingest(_envelope())
    assert res.accepted is True
    assert res.quarantined is False
    assert res.reason == vmi.REASON_OK
    assert res.blob_path.startswith("/korenet-prod/audit/")
    assert res.violation is None
    # no compliance violation emitted
    assert bus.drain(vmi.VectorMeshIngestor.COMPLIANCE_TOPIC) == []


# ------------------------------------------------------------------ gate: quarantine


def test_ingest_quarantines_when_koreid_invalid_and_emits_violation():
    ing, bus = _ingestor()
    res = ing.ingest(_envelope(valid=False))
    assert res.accepted is False
    assert res.quarantined is True
    assert res.reason == vmi.REASON_KOREID_INVALID
    assert res.blob_path.startswith("/quarantine/korenet-prod/")
    events = bus.drain(vmi.VectorMeshIngestor.COMPLIANCE_TOPIC)
    assert len(events) == 1
    payload = events[0].payload
    assert payload["eventType"] == "koreid.policy.violation"
    assert payload["topic"] == "korenet-compliance-errors"
    assert payload["reason"] == vmi.REASON_KOREID_INVALID
    assert payload["koreIdValid"] is False


def test_ingest_quarantines_when_training_not_allowed():
    ing, bus = _ingestor()
    res = ing.ingest(_envelope(training_allowed=False))
    assert res.quarantined is True
    assert res.reason == vmi.REASON_TRAINING_NOT_ALLOWED
    assert len(bus.drain(vmi.VectorMeshIngestor.COMPLIANCE_TOPIC)) == 1


def test_ingest_quarantines_on_content_hash_mismatch():
    ing, bus = _ingestor()
    bad = _envelope()
    bad["content"]["sha256"] = "deadbeef" * 8  # wrong hash
    res = ing.ingest(bad)
    assert res.quarantined is True
    assert res.reason == vmi.REASON_CONTENT_HASH_MISMATCH
    assert len(bus.drain(vmi.VectorMeshIngestor.COMPLIANCE_TOPIC)) == 1


def test_ingest_quarantines_on_schema_invalid():
    ing, bus = _ingestor()
    res = ing.ingest({"schemaVersion": "1.0", "blobId": "x"})  # missing everything
    assert res.quarantined is True
    assert res.reason == vmi.REASON_SCHEMA_INVALID
    assert res.errors  # field-level errors recorded
    events = bus.drain(vmi.VectorMeshIngestor.COMPLIANCE_TOPIC)
    assert len(events) == 1
    assert events[0].payload["eventType"] == "koreid.policy.violation"


def test_ingest_attestation_verifier_rejection_quarantines():
    ing, bus = _ingestor(verifier=lambda env: False)
    res = ing.ingest(_envelope())
    assert res.quarantined is True
    assert res.reason == vmi.REASON_ATTESTATION_FAILED


def test_ingest_attestation_verifier_error_fails_closed():
    def boom(env):
        raise RuntimeError("verifier down")

    ing, bus = _ingestor(verifier=boom)
    res = ing.ingest(_envelope())
    assert res.quarantined is True
    assert res.reason == vmi.REASON_ATTESTATION_FAILED


def test_disable_hash_enforcement_allows_mismatch():
    ing, bus = _ingestor(enforce_content_hash=False)
    bad = _envelope()
    bad["content"]["sha256"] = "deadbeef" * 8
    res = ing.ingest(bad)
    assert res.accepted is True


def test_compute_content_sha256_prefers_body():
    env = vmi.parse_envelope(_envelope(body="hello"))
    import hashlib

    assert (
        vmi.compute_content_sha256(env.content) == hashlib.sha256(b"hello").hexdigest()
    )
