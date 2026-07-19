"""Tests for the config-drift engine, desired-vs-actual classification,
immutable-violation detection, runbooks, LICK signing, JWT enforcement, and the
upstream fail-closed path.
"""

from __future__ import annotations

import pytest
from cfg.config import Settings
from cfg.drift import assess_resources
from cfg.engine import DriftEngine
from cfg.models import DriftSnapshot, DriftStatus
from cfg.runbooks import (
    RB_ADOPT_DESIRED,
    RB_PRUNE_UNMANAGED,
    RB_RECONCILE,
    RB_REVERT_IMMUTABLE,
)
from cfg.security import JwtVerifier, LickSigner, SecurityError
from cfg.upstream import UpstreamClient, UpstreamError


def test_resource_statuses(settings, resources):
    by = {r.name: r for r in assess_resources(resources, settings)}
    assert by["api"].status == DriftStatus.IN_SYNC
    assert by["logging"].status == DriftStatus.DRIFTED
    assert by["worker"].status == DriftStatus.DRIFTED
    assert by["legacy"].status == DriftStatus.DRIFTED
    assert by["db"].status == DriftStatus.CRITICAL


def test_drift_detail(settings, resources):
    by = {r.name: r for r in assess_resources(resources, settings)}
    assert by["logging"].changed_keys == ["level"]
    assert by["worker"].missing_keys == ["cpu"]
    assert by["legacy"].extra_keys == ["debugFlag"]
    assert by["db"].immutable_violations == ["storageClass"]
    # An immutable-only drift does not also appear as a mutable change.
    assert by["db"].changed_keys == []
    assert by["api"].drift_count == 0


def test_ignore_keys_suppress_drift():
    s = Settings(lick_allow_dev_key=True)
    from cfg.models import Resource

    r = Resource(
        name="x",
        desired={"a": "1"},
        actual={"a": "1", "resourceVersion": "998"},
    )
    d = assess_resources([r], s)[0]
    # resourceVersion is in the default ignore list -> not counted as extra.
    assert d.status == DriftStatus.IN_SYNC
    assert d.extra_keys == []


def test_engine_signed_report_and_proposals(signer, settings, resources):
    engine = DriftEngine(settings, signer)
    report = engine.analyze(DriftSnapshot(resources=resources), "cid-1")
    assert report.correlation_id == "cid-1"
    assert report.resource_count == 5
    assert report.all_in_sync is False
    assert report.critical_count == 1
    assert report.drifted_count == 3
    assert report.lick_signature["algorithm"] == "HMAC-SHA256"

    ids = {p.runbook_id for p in report.proposals}
    assert RB_REVERT_IMMUTABLE in ids
    assert RB_RECONCILE in ids
    assert RB_ADOPT_DESIRED in ids
    assert RB_PRUNE_UNMANAGED in ids
    for p in report.proposals:
        assert p.confirmation_phrase == f"CONFIRM RUNBOOK EXECUTION: {p.runbook_id}"


def test_lick_sign_and_verify(signer):
    payload = {"a": 1, "b": "two"}
    sig = signer.sign(payload)
    assert signer.verify(payload, sig) is True
    assert signer.verify({"a": 2}, sig) is False


def test_lick_disabled_refuses():
    disabled = LickSigner(Settings(lick_allow_dev_key=False))
    assert disabled.enabled is False
    with pytest.raises(SecurityError):
        disabled.sign({"x": 1})


def test_jwt_enforced_missing_token():
    verifier = JwtVerifier(Settings(auth_enforce=True))
    with pytest.raises(SecurityError) as exc:
        verifier.verify(None)
    assert exc.value.http_status == 401


def test_jwt_not_enforced_anonymous():
    verifier = JwtVerifier(Settings(auth_enforce=False))
    claims = verifier.verify(None)
    assert claims["sub"] == "anonymous"
    assert claims["verified"] is False


def test_upstream_not_configured_fail_closed():
    client = UpstreamClient(Settings())
    assert client.configured is False
    with pytest.raises(UpstreamError) as exc:
        import asyncio

        asyncio.run(client.snapshot("cid-2"))
    assert exc.value.http_status == 503
