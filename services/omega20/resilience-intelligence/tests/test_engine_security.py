"""Engine, blast-radius, runbook, and security tests for resilience-intelligence."""

from __future__ import annotations

from decimal import Decimal

import pytest
from res2.blastradius import (
    _reverse_dependents,
    _transitive_dependents,
    assess_nodes,
)
from res2.config import Settings
from res2.engine import ResilienceEngine
from res2.models import ResilienceSnapshot, ResilienceState, Severity
from res2.runbooks import (
    RB_ADD_REDUNDANCY,
    RB_DECOUPLE_DEPENDENCY,
    RB_SCHEDULE_DRILL,
    propose,
)
from res2.security import LickSigner, SecurityError, new_correlation_id


def test_correlation_id_is_uuid_v4():
    cid = new_correlation_id()
    assert len(cid) == 36 and cid.count("-") == 4


def test_lick_signer_disabled_without_key_fails_closed():
    signer = LickSigner(Settings(lick_allow_dev_key=False))
    assert signer.enabled is False
    with pytest.raises(SecurityError) as exc:
        signer.sign({"a": 1})
    assert exc.value.code == "LICK_KEY_NOT_PROVISIONED"


def test_lick_sign_and_verify_roundtrip(signer: LickSigner):
    payload = {"report": "x", "n": 5}
    sig = signer.sign(payload)
    assert signer.verify(payload, sig) is True
    tampered = dict(payload)
    tampered["n"] = 6
    assert signer.verify(tampered, sig) is False


def test_transitive_dependents(settings: Settings, snapshot):
    direct = _reverse_dependents(snapshot.nodes)
    # database is depended on by api & worker; portal depends on api.
    deps = _transitive_dependents("database", direct)
    assert deps == {"api", "worker", "portal"}
    # gateway is depended on by api; portal depends on api.
    assert _transitive_dependents("gateway", direct) == {"api", "portal"}
    # leaf with no dependents.
    assert _transitive_dependents("legacy", direct) == set()


def test_spof_detection(settings: Settings, snapshot):
    assessments = {a.name: a for a in assess_nodes(snapshot.nodes, settings)}
    gw = assessments["gateway"]
    assert gw.state == ResilienceState.SPOF
    assert gw.severity == Severity.CRITICAL
    assert gw.is_spof is True
    assert gw.redundant is False


def test_high_blast_radius(settings: Settings, snapshot):
    assessments = {a.name: a for a in assess_nodes(snapshot.nodes, settings)}
    db = assessments["database"]
    assert db.state == ResilienceState.HIGH_BLAST_RADIUS
    assert db.redundant is True
    assert db.is_spof is False
    assert db.blast_radius == 3
    assert isinstance(db.blast_radius_fraction, Decimal)


def test_drill_stale_when_never_drilled(settings: Settings, snapshot):
    assessments = {a.name: a for a in assess_nodes(snapshot.nodes, settings)}
    legacy = assessments["legacy"]
    assert legacy.state == ResilienceState.DRILL_STALE
    assert legacy.severity == Severity.WARNING
    assert legacy.days_since_drill is None


def test_healthy_nodes(settings: Settings, snapshot):
    assessments = {a.name: a for a in assess_nodes(snapshot.nodes, settings)}
    for name in ("api", "worker", "portal", "cache"):
        assert assessments[name].state == ResilienceState.OK


def test_proposals_map_to_correct_runbooks(settings: Settings, snapshot):
    assessments = assess_nodes(snapshot.nodes, settings)
    proposals = propose(assessments)
    ids = {p.runbook_id for p in proposals}
    assert RB_ADD_REDUNDANCY in ids  # gateway
    assert RB_DECOUPLE_DEPENDENCY in ids  # database
    assert RB_SCHEDULE_DRILL in ids  # legacy
    for p in proposals:
        assert p.confirmation_phrase == f"CONFIRM RUNBOOK EXECUTION: {p.runbook_id}"


def test_engine_builds_signed_report(signer: LickSigner, settings: Settings, snapshot):
    engine = ResilienceEngine(settings, signer)
    report = engine.build_report(snapshot, new_correlation_id())
    assert report.node_count == 7
    assert report.spof_count == 1
    assert report.high_blast_radius_count == 1
    assert report.drill_stale_count == 1
    assert report.healthy_count == 4
    assert report.worst_severity == Severity.CRITICAL
    assert report.lick_signature is not None
    signable = report.model_dump(mode="json", exclude={"lick_signature"})
    from res2.security import LickSignature

    sig = LickSignature(
        signature=report.lick_signature["signature"],
        timestamp=report.lick_signature["timestamp"],
        nonce=report.lick_signature["nonce"],
        key_id=report.lick_signature["keyId"],
    )
    assert signer.verify(signable, sig) is True


def test_empty_snapshot_is_healthy(signer: LickSigner, settings: Settings):
    engine = ResilienceEngine(settings, signer)
    from datetime import datetime, timezone

    report = engine.build_report(
        ResilienceSnapshot(generated_at=datetime.now(timezone.utc), nodes=[]),
        new_correlation_id(),
    )
    assert report.node_count == 0
    assert report.worst_severity == Severity.OK
    assert report.proposals == []
