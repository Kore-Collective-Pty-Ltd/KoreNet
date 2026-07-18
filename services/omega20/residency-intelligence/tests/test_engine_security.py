"""Tests for the residency engine, region/jurisdiction mapping, cross-border
flow disposition, sovereignty violations, runbook proposals, LICK signing,
JWT enforcement, and the upstream fail-closed path.
"""

from __future__ import annotations

import asyncio
from decimal import Decimal

import pytest
from res.config import Settings
from res.crossborder import analyze_flows
from res.engine import ResidencyEngine
from res.models import (
    ConformanceState,
    FlowDisposition,
    OverallState,
    ResidencySnapshot,
)
from res.residencymap import analyze_conformance, region_to_jurisdiction
from res.runbooks import (
    RB_BLOCK_FLOW,
    RB_PIN_REPLICATION,
    RB_RELOCATE,
    RB_REVIEW,
)
from res.security import JwtVerifier, LickSignature, LickSigner, SecurityError
from res.upstream import UpstreamClient, UpstreamError


def _snap(stores, flows, policies):
    return ResidencySnapshot(dataStores=stores, dataFlows=flows, policies=policies)


def test_conformance_states(settings, stores, policies):
    result, findings, violations = analyze_conformance(stores, policies, settings)
    by = {c.name: c for c in result}
    assert by["ledger-primary"].state == ConformanceState.CONFORMANT
    assert by["ledger-primary"].jurisdiction == "ZA"
    assert by["ledger-primary"].risk_score == Decimal("0.000000")
    assert by["cust-cache-us"].state == ConformanceState.VIOLATING
    assert by["cust-cache-us"].region_conformant is False
    assert by["cust-cache-us"].risk_score == Decimal("1.000000")
    assert by["analytics-eu"].state == ConformanceState.DEGRADED
    assert by["analytics-eu"].region_conformant is True
    assert by["analytics-eu"].replication_conformant is False
    assert by["analytics-eu"].risk_score == Decimal("0.250000")


def test_sovereignty_violation(settings, stores, policies):
    _, _, violations = analyze_conformance(stores, policies, settings)
    assert len(violations) == 1
    v = violations[0]
    assert v.target == "cust-cache-us"
    assert v.data_class == "pii"
    assert v.jurisdiction == "US"
    assert v.home_jurisdiction == "ZA"


def test_region_to_jurisdiction():
    assert region_to_jurisdiction("southafricanorth") == "ZA"
    assert region_to_jurisdiction("EastUS") == "US"
    assert region_to_jurisdiction("westeurope") == "NL"
    assert region_to_jurisdiction("") == ""
    assert region_to_jurisdiction("marssouth") == ""


def test_cross_border_dispositions(settings, flows, policies):
    result, findings = analyze_flows(flows, policies, settings)
    by = {f.name: f for f in result}
    assert by["intra-za"].disposition == FlowDisposition.WITHIN_JURISDICTION
    assert by["intra-za"].crosses_border is False
    assert by["intra-za"].risk_score == Decimal("0.000000")
    assert by["cust-export-us"].disposition == FlowDisposition.CROSS_BORDER_DISALLOWED
    assert by["cust-export-us"].involves_regulated is True
    assert by["cust-export-us"].crosses_bloc is True
    assert by["cust-export-us"].risk_score == Decimal("1.000000")
    assert (
        by["analytics-eu-flow"].disposition
        == FlowDisposition.CROSS_BORDER_PERMITTED
    )
    assert by["analytics-eu-flow"].risk_score == Decimal("0.100000")
    codes = {f.code for f in findings}
    assert "CROSS_BORDER_DISALLOWED" in codes


def test_engine_signed_report_and_proposals(signer, settings, stores, flows, policies):
    engine = ResidencyEngine(settings, signer)
    report = engine.analyze(_snap(stores, flows, policies), "cid-1")
    assert report.correlation_id == "cid-1"
    assert report.store_count == 3
    assert report.flow_count == 3
    assert report.overall_state == OverallState.FAILING
    assert report.all_conformant is False
    assert report.lick_signature["algorithm"] == "HMAC-SHA256"
    # risks: stores [1.0, 0.25, 0] + flows [1.0, 0.1, 0] -> mean 2.35/6.
    assert report.conformance_score == Decimal("0.608333")

    ids = {p.runbook_id for p in report.proposals}
    assert RB_RELOCATE in ids  # cust-cache-us (violating + region)
    assert RB_PIN_REPLICATION in ids  # analytics-eu replica drift
    assert RB_BLOCK_FLOW in ids  # cust-export-us disallowed
    for p in report.proposals:
        assert p.confirmation_phrase == f"CONFIRM RUNBOOK EXECUTION: {p.runbook_id}"

    relocate_targets = [
        p.target for p in report.proposals if p.runbook_id == RB_RELOCATE
    ]
    assert relocate_targets == ["cust-cache-us"]


def test_missing_policy_review_proposal(signer, settings, stores, flows):
    # No policies at all -> defaults applied, MISSING_POLICY finding per dataset,
    # and a residency-review proposal per unique dataset.
    engine = ResidencyEngine(settings, signer)
    report = engine.analyze(_snap(stores, flows, []), "cid-mp")
    review_targets = {
        p.target for p in report.proposals if p.runbook_id == RB_REVIEW
    }
    assert review_targets == {"customer", "analytics"}
    missing = [f for f in report.findings if f.code == "MISSING_POLICY"]
    assert {f.dataset for f in missing} == {"customer", "analytics"}


def test_signature_verifies(signer, settings, stores, flows, policies):
    report = ResidencyEngine(settings, signer).analyze(
        _snap(stores, flows, policies), "cid-3"
    )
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


def test_healthy_snapshot_no_proposals():
    from res.models import DataStore, ResidencyPolicy

    store = DataStore(
        name="ok",
        dataset="customer",
        region="southafricanorth",
        dataClasses=["pii"],
    )
    policy = ResidencyPolicy(
        dataset="customer",
        allowedRegions=["southafricanorth"],
        homeJurisdiction="ZA",
        sovereigntyClasses=["pii"],
    )
    signer = LickSigner(Settings(lick_allow_dev_key=True))
    report = ResidencyEngine(Settings(lick_allow_dev_key=True), signer).analyze(
        ResidencySnapshot(dataStores=[store], dataFlows=[], policies=[policy]),
        "cid-h",
    )
    assert report.overall_state == OverallState.HEALTHY
    assert report.all_conformant is True
    assert report.conformance_score == Decimal("1.000000")
    assert report.proposals == []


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
    client = UpstreamClient(Settings(metrics_api_base_url=None))
    assert client.configured is False
    with pytest.raises(UpstreamError) as exc:
        asyncio.run(client.snapshot("cid"))
    assert exc.value.code == "UPSTREAM_NOT_CONFIGURED"


def test_upstream_parse_snapshot():
    body = {
        "dataStores": [
            {
                "name": "s1",
                "dataset": "customer",
                "region": "southafricanorth",
                "dataClasses": ["pii"],
            }
        ],
        "dataFlows": [
            {
                "name": "f1",
                "dataset": "customer",
                "sourceRegion": "southafricanorth",
                "destRegion": "eastus",
                "dataClasses": ["pii"],
            }
        ],
        "policies": [
            {"dataset": "customer", "allowedRegions": ["southafricanorth"]}
        ],
    }
    snap = UpstreamClient.parse_snapshot(body)
    assert len(snap.data_stores) == 1
    assert snap.data_stores[0].region == "southafricanorth"
    assert len(snap.data_flows) == 1
    assert snap.data_flows[0].dest_region == "eastus"
    assert len(snap.policies) == 1
