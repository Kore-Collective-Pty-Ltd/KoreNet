"""KoreNode Intelligence Engine tests (OmegaPrime Wave 006)."""

from __future__ import annotations

import pytest

from supernode_autoops import intel


def _registry():
    return {
        "schema": "korenet.supernode-registry/v1",
        "mode": "FAIL_CLOSED",
        "nodes": [
            {"id": "SN-A", "displayName": "Node A", "category": "INSTITUTIONAL",
             "hosting": "KORENET_HOSTED", "status": "BANK_EVIDENCE_PARTIAL"},
            {"id": "SN-B", "displayName": "Node B", "category": "OPERATIONAL",
             "hosting": "KORENET_HOSTED", "status": "LIVE_HTTP"},
        ],
    }


DIMS = ["Discovery", "Identity", "Ownership", "Registration",
        "Enrollment", "Security", "Networking", "Trust",
        "Federation", "Services", "Data", "Events", "AI",
        "Memory", "Banking", "Settlement", "Audit",
        "Observability", "Resilience", "Governance",
        "Production", "Omega"]


def _matrix():
    dims_all_pass = {d: "PASS" for d in DIMS}
    dims_gap = dict(dims_all_pass)
    dims_gap.update({"Banking": "NOT_EVIDENCED", "Settlement": "NOT_EVIDENCED",
                     "Omega": "NOT_EVIDENCED"})
    return {
        "schema": "korenet.supernode-certification-matrix/v1",
        "dimensions": DIMS,
        "nodes": [
            {"id": "SN-A", "displayName": "Node A", "category": "INSTITUTIONAL",
             "hosting": "KORENET_HOSTED", "status": "BANK_EVIDENCE_PARTIAL",
             "certification": "NOT_CERTIFIED", "dimensions": dims_gap},
            {"id": "SN-B", "displayName": "Node B", "category": "OPERATIONAL",
             "hosting": "KORENET_HOSTED", "status": "LIVE_HTTP",
             "certification": "CERTIFIED", "dimensions": dims_all_pass},
        ],
    }


def test_estate_rollup():
    out = intel.compute_intelligence(_registry(), _matrix())
    assert out["schema"] == intel.SCHEMA
    assert out["estate"]["nodes"] == 2
    assert out["estate"]["certified"] == 1
    assert out["estate"]["byCertification"]["CERTIFIED"] == 1
    assert out["estate"]["byRiskTier"]["NEAR_CERTIFIED"] == 1
    assert out["estate"]["byRiskTier"]["ON_TRACK"] == 1


def test_per_node_coverage_and_gaps():
    out = intel.compute_intelligence(_registry(), _matrix())
    a = next(n for n in out["nodes"] if n["id"] == "SN-A")
    b = next(n for n in out["nodes"] if n["id"] == "SN-B")
    assert a["dimensionsPassed"] == 19
    assert a["coveragePct"] == pytest.approx(86.4, abs=0.1)
    assert "Banking" in a["outstandingDimensions"]
    assert "Settlement" in a["outstandingDimensions"]
    assert b["coveragePct"] == 100.0
    assert b["riskTier"] == "ON_TRACK"


def test_dimension_gap_heatmap():
    out = intel.compute_intelligence(_registry(), _matrix())
    gaps = out["dimensionGaps"]
    assert gaps["Banking"] == 1
    assert gaps["Settlement"] == 1
    assert gaps["Omega"] == 1
    # PASS dims must not appear as gaps
    assert "Discovery" not in gaps


def test_missing_matrix_node_is_honest_gap():
    reg = _registry()
    reg["nodes"].append({"id": "SN-C", "status": "NOT_STARTED"})
    out = intel.compute_intelligence(reg, _matrix())
    c = next(n for n in out["nodes"] if n["id"] == "SN-C")
    assert c["certification"] == "NOT_CERTIFIED"
    assert c["dimensionsPassed"] == 0
    assert c["coveragePct"] == 0.0
    assert c["riskTier"] == "HIGH_RISK"


def test_state_merge_adds_stage():
    state = {"nodes": [{"id": "SN-A", "currentStage": "REGISTRATION",
                        "nextStage": "IDENTITY_ISSUANCE",
                        "waitingOn": {"owner": "Engineering"}}]}
    out = intel.compute_intelligence(_registry(), _matrix(), state)
    a = next(n for n in out["nodes"] if n["id"] == "SN-A")
    assert a["stage"] == "REGISTRATION"
    assert a["nextStage"] == "IDENTITY_ISSUANCE"
    assert a["waitingOn"] == "Engineering"


def test_no_matrix_is_fail_open_report():
    out = intel.compute_intelligence(_registry(), None)
    assert out["estate"]["nodes"] == 2
    assert all(n["certification"] == "NOT_CERTIFIED" for n in out["nodes"])


def test_top_risk_ordering():
    out = intel.compute_intelligence(_registry(), _matrix())
    assert out["topRiskNodes"][0]["id"] == "SN-A"
    assert len(out["topRiskNodes"]) <= 10
