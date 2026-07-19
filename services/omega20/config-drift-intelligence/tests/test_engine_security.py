"""Engine, drift, runbook, and security tests for config-drift-intelligence."""

from __future__ import annotations

from decimal import Decimal

import pytest
from cfg.config import Settings
from cfg.drift import _is_sensitive, assess_resource, assess_resources
from cfg.engine import DriftEngine
from cfg.models import ChangeType, DriftSnapshot, DriftState, Severity
from cfg.runbooks import (
    RB_IMPORT_TO_IAC,
    RB_RECONCILE,
    RB_SCHEDULE_RECONCILE,
    propose,
)
from cfg.security import LickSigner, SecurityError, new_correlation_id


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


def test_is_sensitive_matches_segments():
    fields = ["image", "replicas", "resources.limits.cpu"]
    assert _is_sensitive("spec.template.spec.containers.0.image", fields) is True
    assert _is_sensitive("spec.replicas", fields) is True
    assert _is_sensitive("resources.limits.cpu", fields) is True
    assert _is_sensitive("metadata.labels.app", fields) is False


def test_sensitive_image_drift_is_critical(settings: Settings, snapshot):
    a = {x.name: x for x in assess_resources(snapshot.resources, settings)}["api"]
    assert a.state == DriftState.DRIFTED
    assert a.severity == Severity.CRITICAL
    assert a.sensitive_drift is True
    assert a.drifted_field_count == 1
    assert isinstance(a.drift_fraction, Decimal)
    assert a.drifts[0].change_type == ChangeType.CHANGED


def test_non_sensitive_drift_is_warning(settings: Settings, snapshot):
    a = {x.name: x for x in assess_resources(snapshot.resources, settings)}["portal"]
    assert a.state == DriftState.DRIFTED
    assert a.severity == Severity.WARNING
    assert a.sensitive_drift is False


def test_unmanaged_resource(settings: Settings, snapshot):
    a = {x.name: x for x in assess_resources(snapshot.resources, settings)}["legacy-cm"]
    assert a.state == DriftState.UNMANAGED
    assert a.severity == Severity.WARNING


def test_reconcile_stale(settings: Settings, snapshot):
    a = {x.name: x for x in assess_resources(snapshot.resources, settings)}["cache"]
    assert a.state == DriftState.RECONCILE_STALE
    assert a.severity == Severity.WARNING
    assert a.reconcile_stale_ratio is not None


def test_healthy_resource(settings: Settings, snapshot):
    a = {x.name: x for x in assess_resources(snapshot.resources, settings)}["worker"]
    assert a.state == DriftState.OK
    assert a.severity == Severity.OK
    assert a.drifted_field_count == 0


def test_missing_and_extra_change_types(settings: Settings):
    from cfg.models import ConfigResource, ResourceKind

    r = ConfigResource(
        name="x",
        kind=ResourceKind.CONFIGMAP,
        managed_by="helm",
        desired={"a": "1", "b": "2"},
        actual={"a": "1", "c": "3"},
        last_reconciled_days_ago=0,
    )
    a = assess_resource(r, settings)
    kinds = {d.field: d.change_type for d in a.drifts}
    assert kinds["b"] == ChangeType.MISSING
    assert kinds["c"] == ChangeType.EXTRA


def test_proposals_map_to_correct_runbooks(settings: Settings, snapshot):
    proposals = propose(assess_resources(snapshot.resources, settings))
    ids = {p.runbook_id for p in proposals}
    assert RB_RECONCILE in ids  # api / portal
    assert RB_IMPORT_TO_IAC in ids  # legacy-cm
    assert RB_SCHEDULE_RECONCILE in ids  # cache
    for p in proposals:
        assert p.confirmation_phrase == f"CONFIRM RUNBOOK EXECUTION: {p.runbook_id}"


def test_engine_builds_signed_report(signer: LickSigner, settings: Settings, snapshot):
    engine = DriftEngine(settings, signer)
    report = engine.build_report(snapshot, new_correlation_id())
    assert report.resource_count == 5
    assert report.drifted_count == 2
    assert report.unmanaged_count == 1
    assert report.reconcile_stale_count == 1
    assert report.healthy_count == 1
    assert report.worst_severity == Severity.CRITICAL
    assert report.lick_signature is not None
    signable = report.model_dump(mode="json", exclude={"lick_signature"})
    from cfg.security import LickSignature

    sig = LickSignature(
        signature=report.lick_signature["signature"],
        timestamp=report.lick_signature["timestamp"],
        nonce=report.lick_signature["nonce"],
        key_id=report.lick_signature["keyId"],
    )
    assert signer.verify(signable, sig) is True


def test_empty_snapshot_is_healthy(signer: LickSigner, settings: Settings):
    from datetime import datetime, timezone

    engine = DriftEngine(settings, signer)
    report = engine.build_report(
        DriftSnapshot(generated_at=datetime.now(timezone.utc), resources=[]),
        new_correlation_id(),
    )
    assert report.resource_count == 0
    assert report.worst_severity == Severity.OK
    assert report.proposals == []
