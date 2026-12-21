"""Tests for the capacity engine, headroom, HPA, node pools, forecasts, runbooks,
LICK signing, JWT enforcement, and the upstream fail-closed path.
"""

from __future__ import annotations

import asyncio
from decimal import Decimal

import pytest
from cap.config import Settings
from cap.engine import CapacityEngine
from cap.headroom import analyze_headroom, recommend_hpa
from cap.models import CapacitySnapshot, ProvisioningState, ScaleAction
from cap.nodepools import analyze_node_pools
from cap.runbooks import RB_RIGHTSIZE, RB_SCALE_DOWN, RB_SCALE_UP, RB_TUNE_HPA
from cap.security import JwtVerifier, LickSignature, LickSigner, SecurityError
from cap.upstream import UpstreamClient, UpstreamError


def _snap(workloads, pools):
    return CapacitySnapshot(workloads=workloads, nodePools=pools)


def test_headroom_states(settings, workloads):
    by = {h.name: h for h in analyze_headroom(workloads, settings)}
    assert by["api"].state == ProvisioningState.UNDER_PROVISIONED
    assert by["api"].cpu_utilization == Decimal("0.95")
    assert by["batch"].state == ProvisioningState.OVER_PROVISIONED
    assert by["web"].state == ProvisioningState.HEALTHY


def test_hpa_recommendations(settings, workloads):
    recs = {r.name: r for r in recommend_hpa(workloads, settings)}
    # api: needs ~5 replicas > hpaMax 4 -> raise ceiling.
    assert recs["api"].recommended_max == 5
    assert recs["api"].current_max == 4
    # batch: low load -> lower min from 3.
    assert recs["batch"].recommended_min == 1
    # web has no HPA -> no recommendation.
    assert "web" not in recs


def test_node_pool_actions(settings, node_pools):
    statuses, _ = analyze_node_pools(node_pools, settings)
    by = {s.pool: s for s in statuses}
    assert by["prod"].scale_action == ScaleAction.SCALE_UP
    assert by["prod"].cpu_saturation == Decimal("0.9")
    assert by["prod"].recommended_node_count >= 4
    assert by["dev"].scale_action == ScaleAction.SCALE_DOWN
    assert by["dev"].recommended_node_count < 4
    assert by["staging"].scale_action == ScaleAction.HOLD


def test_saturation_forecast(settings, node_pools):
    forecasts = {f.pool: f for f in analyze_node_pools(node_pools, settings)[1]}
    # staging: 0.7 growing 5%/day -> (0.85-0.7)/(0.7*0.05) = 4.29 days, within 30.
    assert forecasts["staging"].saturation_within_horizon is True
    assert forecasts["staging"].days_to_saturation == Decimal("4.29")
    # prod already saturated -> 0 days.
    assert forecasts["prod"].days_to_saturation == Decimal("0.00")
    # dev: no growth -> never.
    assert forecasts["dev"].saturation_within_horizon is False
    assert forecasts["dev"].days_to_saturation is None


def test_engine_signed_report_and_proposals(signer, settings, workloads, node_pools):
    engine = CapacityEngine(settings, signer)
    report = engine.analyze(_snap(workloads, node_pools), "cid-1")
    assert report.correlation_id == "cid-1"
    assert report.workload_count == 3
    assert report.node_pool_count == 3
    assert report.all_pools_healthy is False  # prod SCALE_UP
    assert report.lick_signature["algorithm"] == "HMAC-SHA256"

    ids = {p.runbook_id for p in report.proposals}
    assert RB_SCALE_UP in ids  # prod + staging forecast
    assert RB_SCALE_DOWN in ids  # dev
    assert RB_TUNE_HPA in ids  # api + batch
    assert RB_RIGHTSIZE in ids  # api under, batch over
    for p in report.proposals:
        assert p.confirmation_phrase == f"CONFIRM RUNBOOK EXECUTION: {p.runbook_id}"

    up_targets = [p.target for p in report.proposals if p.runbook_id == RB_SCALE_UP]
    assert "prod" in up_targets and "staging" in up_targets
    # prod scale-up is proposed once (status), not duplicated by the forecast.
    assert up_targets.count("prod") == 1


def test_signature_verifies(signer, settings, workloads, node_pools):
    report = CapacityEngine(settings, signer).analyze(
        _snap(workloads, node_pools), "cid-3"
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


def test_healthy_snapshot_no_scale():
    from cap.models import NodePool

    pool = NodePool(
        name="ok",
        nodeCount=3,
        allocatableCpuMillis=10000,
        allocatableMemMib=40000,
        requestedCpuMillis=5000,
        requestedMemMib=20000,
        growthRateDaily=0.0,
    )
    signer = LickSigner(Settings(lick_allow_dev_key=True))
    report = CapacityEngine(Settings(lick_allow_dev_key=True), signer).analyze(
        CapacitySnapshot(workloads=[], nodePools=[pool]), "cid-h"
    )
    assert report.all_pools_healthy is True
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
        "workloads": [
            {
                "name": "w1",
                "replicas": 2,
                "cpuRequestMillis": 500,
                "cpuUsageP95Millis": 400,
                "memRequestMib": 256,
                "memUsageP95Mib": 128,
            }
        ],
        "nodePools": [
            {
                "name": "p1",
                "nodeCount": 2,
                "allocatableCpuMillis": 4000,
                "requestedCpuMillis": 2000,
            }
        ],
    }
    snap = UpstreamClient.parse_snapshot(body)
    assert len(snap.workloads) == 1
    assert snap.workloads[0].cpu_request_millis == 500
    assert len(snap.node_pools) == 1
    assert snap.node_pools[0].node_count == 2
