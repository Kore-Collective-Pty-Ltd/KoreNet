"""Engine, lifecycle, runbook, and security tests for secrets-intelligence."""

from __future__ import annotations

from datetime import datetime, timezone
from decimal import Decimal

import pytest
from sec.config import Settings
from sec.engine import SecretsEngine
from sec.lifecycle import assess_item, assess_items
from sec.models import (
    ItemKind,
    LifecycleState,
    SecretItem,
    SecretsSnapshot,
    Severity,
)
from sec.runbooks import (
    RB_RENEW_CERT,
    RB_REVOKE_EXPOSED,
    RB_ROTATE_SECRET,
    propose,
)
from sec.security import LickSigner, SecurityError, new_correlation_id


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


def test_expired_item_is_critical(settings: Settings):
    item = SecretItem(
        name="k",
        kind=ItemKind.KEY,
        source="kv",
        created_at=datetime(2020, 1, 1, tzinfo=timezone.utc),
        expires_at=datetime(2020, 6, 1, tzinfo=timezone.utc),
        last_rotated_at=datetime(2020, 1, 1, tzinfo=timezone.utc),
        rotation_sla_days=180,
    )
    a = assess_item(item, datetime.now(timezone.utc), settings)
    assert a.state == LifecycleState.EXPIRED
    assert a.severity == Severity.CRITICAL
    assert a.days_to_expiry is not None and a.days_to_expiry < 0


def test_exposure_dominates_other_states(settings: Settings, snapshot):
    leaked = [i for i in snapshot.items if i.name == "leaked-token"][0]
    a = assess_item(leaked, datetime.now(timezone.utc), settings)
    assert a.state == LifecycleState.EXPOSED
    assert a.severity == Severity.CRITICAL


def test_rotation_stale_ratio_is_decimal(settings: Settings):
    item = SecretItem(
        name="s",
        kind=ItemKind.SECRET,
        source="kv",
        created_at=datetime(2020, 1, 1, tzinfo=timezone.utc),
        expires_at=None,
        last_rotated_at=datetime(2020, 1, 1, tzinfo=timezone.utc),
        rotation_sla_days=90,
    )
    a = assess_item(item, datetime.now(timezone.utc), settings)
    assert a.state == LifecycleState.ROTATION_STALE
    assert isinstance(a.rotation_stale_ratio, Decimal)
    assert a.rotation_stale_ratio >= Decimal("1.0")


def test_healthy_item(settings: Settings, snapshot):
    healthy = [i for i in snapshot.items if i.name == "api-signing-key"][0]
    a = assess_item(healthy, datetime.now(timezone.utc), settings)
    assert a.state == LifecycleState.OK
    assert a.severity == Severity.OK


def test_assess_items_count(settings: Settings, snapshot):
    assessments = assess_items(snapshot.items, datetime.now(timezone.utc), settings)
    assert len(assessments) == len(snapshot.items)


def test_proposals_map_to_correct_runbooks(settings: Settings, snapshot):
    assessments = assess_items(snapshot.items, datetime.now(timezone.utc), settings)
    proposals = propose(assessments)
    ids = {p.runbook_id for p in proposals}
    assert RB_REVOKE_EXPOSED in ids  # leaked-token
    assert RB_RENEW_CERT in ids  # edge-tls-cert expiring
    assert RB_ROTATE_SECRET in ids  # legacy key / db-password
    for p in proposals:
        assert p.confirmation_phrase == f"CONFIRM RUNBOOK EXECUTION: {p.runbook_id}"


def test_engine_builds_signed_report(signer: LickSigner, settings: Settings, snapshot):
    engine = SecretsEngine(settings, signer)
    report = engine.build_report(snapshot, new_correlation_id())
    assert report.item_count == len(snapshot.items)
    assert report.exposed_count == 1
    assert report.expired_count == 1
    assert report.expiring_count == 1
    assert report.rotation_stale_count == 1
    assert report.healthy_count == 1
    assert report.worst_severity == Severity.CRITICAL
    assert report.lick_signature is not None
    # Signature must verify against the signable projection.
    signable = report.model_dump(mode="json", exclude={"lick_signature"})
    from sec.security import LickSignature

    sig = LickSignature(
        signature=report.lick_signature["signature"],
        timestamp=report.lick_signature["timestamp"],
        nonce=report.lick_signature["nonce"],
        key_id=report.lick_signature["keyId"],
    )
    assert signer.verify(signable, sig) is True


def test_empty_snapshot_is_healthy(signer: LickSigner, settings: Settings):
    engine = SecretsEngine(settings, signer)
    report = engine.build_report(
        SecretsSnapshot(generated_at=datetime.now(timezone.utc), items=[]),
        new_correlation_id(),
    )
    assert report.item_count == 0
    assert report.worst_severity == Severity.OK
    assert report.proposals == []
