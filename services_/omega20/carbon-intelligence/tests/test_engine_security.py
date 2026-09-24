"""Tests for the carbon engine, footprint math, region recommendations,
propose-only runbooks, LICK signing, JWT enforcement, and upstream fail-closed.
"""

from __future__ import annotations

import asyncio
from decimal import Decimal

import pytest
from carb.carbon import compute_footprints, recommend_regions
from carb.config import Settings
from carb.engine import CarbonEngine
from carb.models import CarbonSnapshot, Severity
from carb.runbooks import RB_RESCHEDULE, RB_REVIEW, RB_RIGHTSIZE
from carb.security import JwtVerifier, LickSignature, LickSigner, SecurityError
from carb.upstream import UpstreamClient, UpstreamError


def _snap(workloads, regions):
    return CarbonSnapshot(workloads=workloads, regions=regions)


def test_footprint_math_and_severity(settings, workloads, regions):
    fps = {f.name: f for f in compute_footprints(_snap(workloads, regions), settings)}
    # batch: 142.912 W * 730h / 1000 = 104.32576 kWh; * 800/1000 = 83.460608 kg
    assert fps["batch"].energy_kwh == Decimal("104.325760")
    assert fps["batch"].kg_co2e == Decimal("83.460608")
    assert fps["batch"].severity == Severity.CRITICAL
    # ml: HIGH; web: LOW
    assert fps["ml"].severity == Severity.HIGH
    assert fps["web"].kg_co2e == Decimal("1.536942")
    assert fps["web"].severity == Severity.LOW


def test_footprints_sorted_desc(settings, workloads, regions):
    fps = compute_footprints(_snap(workloads, regions), settings)
    assert [f.name for f in fps] == ["batch", "ml", "web"]


def test_region_recommendation(settings, workloads, regions):
    recs = recommend_regions(_snap(workloads, regions), settings)
    # Only 'batch' (dirty region, high saving) qualifies.
    assert len(recs) == 1
    assert recs[0].name == "batch"
    assert recs[0].target_region == "green-north"
    assert recs[0].saving_kg_co2e > Decimal("70")


def test_no_recommendation_without_regions(settings, workloads):
    assert recommend_regions(_snap(workloads, []), settings) == []


def test_engine_signed_report_and_proposals(signer, settings, workloads, regions):
    engine = CarbonEngine(settings, signer)
    report = engine.analyze(_snap(workloads, regions), "cid-1")
    assert report.correlation_id == "cid-1"
    assert report.workload_count == 3
    assert report.total_kg_co2e > Decimal("100")
    assert report.potential_saving_kg_co2e > Decimal("70")
    assert report.lick_signature["algorithm"] == "HMAC-SHA256"

    ids = {p.runbook_id for p in report.proposals}
    assert RB_RESCHEDULE in ids  # batch
    assert RB_RIGHTSIZE in ids  # ml (HIGH, clean region, no reschedule)
    assert RB_REVIEW in ids  # total footprint high
    for p in report.proposals:
        assert p.confirmation_phrase == f"CONFIRM RUNBOOK EXECUTION: {p.runbook_id}"

    # batch is rescheduled, not also rightsized (dedup).
    reschedule_targets = [
        p.target for p in report.proposals if p.runbook_id == RB_RESCHEDULE
    ]
    rightsize_targets = [
        p.target for p in report.proposals if p.runbook_id == RB_RIGHTSIZE
    ]
    assert "default/batch" in reschedule_targets
    assert "default/batch" not in rightsize_targets
    assert "default/ml" in rightsize_targets


def test_default_grid_intensity_when_region_unknown(settings):
    from carb.models import Workload

    w = Workload(
        name="orphan",
        region="nowhere",
        cpuMillicores=1000,
        memoryMib=1024,
        replicas=1,
        runtimeHours=1.0,
    )
    fp = compute_footprints(_snap([w], []), settings)[0]
    # default intensity 450 used; energy > 0, kg > 0.
    assert fp.grid_intensity == Decimal("450.000")
    assert fp.kg_co2e > Decimal("0")


def test_signature_verifies(signer, settings, workloads, regions):
    report = CarbonEngine(settings, signer).analyze(_snap(workloads, regions), "cid-3")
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
    client = UpstreamClient(Settings(metrics_api_base_url=None))
    assert client.configured is False
    with pytest.raises(UpstreamError) as exc:
        asyncio.run(client.snapshot("cid"))
    assert exc.value.code == "UPSTREAM_NOT_CONFIGURED"


def test_upstream_parse_snapshot():
    body = {
        "workloads": [
            {
                "name": "w1",
                "region": "r1",
                "cpuMillicores": 500,
                "memoryMib": 512,
                "replicas": 1,
                "runtimeHours": 10,
            }
        ],
        "regions": [{"name": "r1", "gridIntensity": 100, "renewableFraction": 0.7}],
    }
    snap = UpstreamClient.parse_snapshot(body)
    assert len(snap.workloads) == 1
    assert snap.workloads[0].cpu_millicores == 500
    assert len(snap.regions) == 1
    assert snap.regions[0].grid_intensity == 100
