"""Tests for the release-train engine, checks, collision detection, runbooks,
LICK signing, JWT enforcement, and the upstream fail-closed path.
"""

from __future__ import annotations

from decimal import Decimal

import pytest
from rel.checks import detect_collisions, score_services
from rel.config import Settings
from rel.engine import ReleaseEngine
from rel.models import DimensionStatus, ServiceStatus
from rel.runbooks import (
    RB_EXTEND_FREEZE,
    RB_HOLD_SERVICE,
    RB_RESOLVE_COLLISION,
    RB_SCHEDULE_TRAIN,
)
from rel.security import JwtVerifier, LickSigner, SecurityError
from rel.upstream import UpstreamClient, UpstreamError


def test_service_states(settings, train):
    by = {r.name: r for r in score_services(train.services, settings)}
    assert by["billing"].status == ServiceStatus.READY
    assert by["payments"].status == ServiceStatus.BLOCKED
    assert by["notifications"].status == ServiceStatus.AT_RISK


def test_dimension_statuses(settings, train):
    by = {r.name: r for r in score_services(train.services, settings)}
    payments = by["payments"]
    assert payments.tests.status == DimensionStatus.FAIL
    assert payments.dependencies.status == DimensionStatus.FAIL
    assert payments.freeze.status == DimensionStatus.FAIL
    assert payments.blockers.status == DimensionStatus.FAIL
    assert payments.approvals.status == DimensionStatus.FAIL
    assert by["billing"].tests.status == DimensionStatus.PASS
    assert by["notifications"].blockers.status == DimensionStatus.WARN
    assert by["notifications"].approvals.status == DimensionStatus.WARN


def test_exact_scores(settings, train):
    by = {r.name: r for r in score_services(train.services, settings)}
    assert by["billing"].readiness_score == Decimal("1.0000")
    assert by["payments"].readiness_score == Decimal("0.1200")
    assert by["notifications"].readiness_score == Decimal("0.8833")


def test_collision_detection(settings, train):
    collisions = detect_collisions(train.services, settings)
    assert len(collisions) == 1
    ledger = collisions[0]
    assert ledger.interface == "ledger-api"
    assert ledger.services == ["billing", "payments"]
    assert ledger.severity == "MEDIUM"


def test_engine_signed_report_and_proposals(signer, settings, train):
    engine = ReleaseEngine(settings, signer)
    report = engine.analyze(train, "cid-1")
    assert report.correlation_id == "cid-1"
    assert report.train == "train-2026-05"
    assert report.service_count == 3
    assert report.all_services_ready is False
    assert report.blocked_count == 1
    assert report.collision_count == 1
    assert report.lick_signature["algorithm"] == "HMAC-SHA256"

    ids = {p.runbook_id for p in report.proposals}
    assert RB_HOLD_SERVICE in ids
    assert RB_EXTEND_FREEZE in ids
    assert RB_RESOLVE_COLLISION in ids
    assert RB_SCHEDULE_TRAIN not in ids
    for p in report.proposals:
        assert p.confirmation_phrase == f"CONFIRM RUNBOOK EXECUTION: {p.runbook_id}"
        assert p.execution_tool == "runbooks_execute"


def test_schedule_when_all_ready(signer, settings, ready_train):
    engine = ReleaseEngine(settings, signer)
    report = engine.analyze(ready_train, "cid-ready")
    assert report.all_services_ready is True
    assert report.collision_count == 0
    ids = {p.runbook_id for p in report.proposals}
    assert RB_SCHEDULE_TRAIN in ids
    assert RB_HOLD_SERVICE not in ids


def test_lick_sign_and_verify(signer):
    payload = {"a": 1, "b": "two"}
    sig = signer.sign(payload)
    assert sig.to_dict()["algorithm"] == "HMAC-SHA256"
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

        asyncio.run(client.train("cid-2"))
    assert exc.value.http_status == 503
