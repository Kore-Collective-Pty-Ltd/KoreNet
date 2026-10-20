"""Tests for the API-contract engine, breaking-change classification,
deprecation tracking, consumer impact, runbooks, LICK signing, JWT enforcement,
and the upstream fail-closed path.
"""

from __future__ import annotations

import pytest

from api.config import Settings
from api.contract import assess_contract, compare_operation
from api.engine import ContractEngine
from api.models import ChangeStatus, ChangeType, Endpoint
from api.runbooks import (
    RB_BLOCK_BREAKING,
    RB_ENFORCE_SUNSET,
    RB_NOTIFY_CONSUMERS,
    RB_VERSION_BUMP,
)
from api.security import JwtVerifier, LickSigner, SecurityError
from api.upstream import UpstreamClient, UpstreamError


def test_compare_operation_breaking_and_additive():
    base = Endpoint(operationId="x", requiredParams=["a"], responseFields=["f1"])
    added_param = Endpoint(
        operationId="x", requiredParams=["a", "b"], responseFields=["f1"]
    )
    ct, reasons = compare_operation(base, added_param)
    assert ct == ChangeType.BREAKING
    assert any("required parameter 'b'" in r for r in reasons)

    added_field = Endpoint(
        operationId="x", requiredParams=["a"], responseFields=["f1", "f2"]
    )
    ct2, _ = compare_operation(base, added_field)
    assert ct2 == ChangeType.ADDITIVE


def test_assess_contract_classification(settings, snapshot, today):
    changes, deps = assess_contract(snapshot, settings, today)
    by = {c.operation_id: c for c in changes}
    assert by["getUser"].change_type == ChangeType.BREAKING
    assert by["getUser"].status == ChangeStatus.FAIL
    assert by["getUser"].impacted_consumers == ["billing-svc"]
    assert by["listUsers"].change_type == ChangeType.BREAKING
    assert by["listUsers"].impacted_consumers == ["portal"]
    assert by["legacyPing"].change_type == ChangeType.BREAKING
    assert "operation removed" in by["legacyPing"].breaking_reasons
    assert by["createOrder"].change_type == ChangeType.ADDITIVE
    assert by["createOrder"].status == ChangeStatus.PASS
    assert by["getMetrics"].change_type == ChangeType.ADDITIVE
    # getStats is a deprecation, not a breaking change.
    assert by["getStats"].change_type == ChangeType.DEPRECATION

    dep_by = {d.operation_id: d for d in deps}
    assert dep_by["getStats"].overdue is True
    assert dep_by["getStats"].impacted_consumers == ["portal"]


def test_engine_signed_report_and_proposals(signer, settings, snapshot, today):
    engine = ContractEngine(settings, signer)
    report = engine.analyze(snapshot, "cid-1", today)
    assert report.correlation_id == "cid-1"
    assert report.operation_count == 5
    assert report.all_compatible is False
    assert report.breaking_count == 3
    assert report.lick_signature["algorithm"] == "HMAC-SHA256"

    ids = {p.runbook_id for p in report.proposals}
    assert RB_VERSION_BUMP in ids
    assert RB_BLOCK_BREAKING in ids
    assert RB_NOTIFY_CONSUMERS in ids
    assert RB_ENFORCE_SUNSET in ids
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
