"""Tests for the engine, propose-only runbooks, LICK signing, and upstream."""

from __future__ import annotations

import asyncio
from decimal import Decimal

import pytest
from fin.config import Settings
from fin.engine import FinOpsEngine
from fin.models import FinOpsSnapshot
from fin.runbooks import (
    RB_BUDGET_ALERT,
    RB_COMMITMENT,
    RB_DEALLOCATE,
    RB_RIGHTSIZE,
)
from fin.security import JwtVerifier, LickSignature, LickSigner, SecurityError
from fin.upstream import UpstreamClient, UpstreamError


def _snapshot(resources, costs, budgets, commitments):
    return FinOpsSnapshot(
        resources=resources, costs=costs, budgets=budgets, commitments=commitments
    )


def test_engine_signed_report(signer, settings, resources, costs, budgets, commitments):
    engine = FinOpsEngine(settings, signer)
    report = engine.analyze(_snapshot(resources, costs, budgets, commitments), "cid-1")
    assert report.correlation_id == "cid-1"
    assert report.total_monthly_cost == Decimal("700.00")  # 200+400+100
    assert report.potential_monthly_savings == Decimal(
        "400.00"
    )  # 200 dealloc + 200 downsize
    assert report.rightsizing and report.anomalies and report.budgets
    assert report.commitment_gaps
    assert report.lick_signature["algorithm"] == "HMAC-SHA256"


def test_engine_proposes_all_classes(
    signer, settings, resources, costs, budgets, commitments
):
    engine = FinOpsEngine(settings, signer)
    report = engine.analyze(_snapshot(resources, costs, budgets, commitments), "cid-2")
    ids = {p.runbook_id for p in report.proposals}
    assert RB_DEALLOCATE in ids
    assert RB_RIGHTSIZE in ids
    assert RB_BUDGET_ALERT in ids
    assert RB_COMMITMENT in ids
    for p in report.proposals:
        assert p.confirmation_phrase == f"CONFIRM RUNBOOK EXECUTION: {p.runbook_id}"


def test_signature_verifies(signer, settings, resources, costs, budgets, commitments):
    engine = FinOpsEngine(settings, signer)
    report = engine.analyze(_snapshot(resources, costs, budgets, commitments), "cid-3")
    signable = report.model_dump(mode="json", by_alias=True, exclude={"lick_signature"})
    sig = report.lick_signature
    assert signer.verify(
        signable,
        LickSignature(
            signature=sig["signature"],
            timestamp=sig["timestamp"],
            nonce=sig["nonce"],
            key_id=sig["keyId"],
        ),
    )


def test_lick_disabled_without_key():
    s = LickSigner(Settings(lick_allow_dev_key=False))
    assert s.enabled is False
    with pytest.raises(SecurityError) as exc:
        s.sign({"a": 1})
    assert exc.value.code == "LICK_KEY_NOT_PROVISIONED"


def test_jwt_enforced_requires_token():
    with pytest.raises(SecurityError) as exc:
        JwtVerifier(Settings(auth_enforce=True)).verify(None)
    assert exc.value.code == "JWT_MISSING"


def test_upstream_fail_closed():
    client = UpstreamClient(Settings(cost_api_base_url=None))
    assert client.configured is False
    with pytest.raises(UpstreamError) as exc:
        asyncio.run(client.snapshot("cid"))
    assert exc.value.code == "UPSTREAM_NOT_CONFIGURED"


def test_upstream_parse_snapshot():
    body = {
        "resources": [
            {
                "resourceId": "r1",
                "sku": "D2s",
                "monthlyCost": "50",
                "cpuUtilP95": 0.1,
                "memUtilP95": 0.1,
                "idleHours": 700,
                "hoursInMonth": 730,
            }
        ],
        "costs": [{"service": "compute", "amount": "10"}],
        "budgets": [{"scope": "s", "monthlyLimit": "100", "spent": "10"}],
        "commitments": [{"scope": "s", "coveredSpend": "10", "onDemandSpend": "90"}],
    }
    snap = UpstreamClient.parse_snapshot(body)
    assert len(snap.resources) == 1
    assert snap.resources[0].monthly_cost == Decimal("50")
    assert len(snap.commitments) == 1
