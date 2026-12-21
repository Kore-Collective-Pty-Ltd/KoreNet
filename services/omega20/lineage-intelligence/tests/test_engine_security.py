"""End-to-end unit tests for the Data Lineage Intelligence engine and security.

All expected values are hand-computed against the deterministic 9-asset fixture
in ``conftest.py`` (NOW = 2026-01-15T12:00:00Z, dev LICK key enabled).
"""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Dict, List

import pytest
from lin.config import Settings
from lin.engine import LineageEngine
from lin.gaps import detect_gaps
from lin.graph import build_graph
from lin.models import (
    AssetLineage,
    DataAsset,
    GapType,
    LineageEdge,
    LineageInventory,
    LineageStatus,
    Severity,
)
from lin.runbooks import build_proposals
from lin.security import JwtVerifier, LickSignature, LickSigner, SecurityError
from lin.upstream import UpstreamClient, UpstreamError


def _by_id(records: List[AssetLineage]) -> Dict[str, AssetLineage]:
    return {r.asset_id: r for r in records}


# --------------------------------------------------------------------------- #
# Scoring                                                                      #
# --------------------------------------------------------------------------- #


def test_exact_lineage_scores(inventory, settings, now):
    graph = build_graph(inventory, settings, now)
    scores = {r.asset_id: r.lineage_score for r in graph.assets}
    assert scores == {
        "raw_feed": Decimal("1.0000"),
        "staging": Decimal("0.8500"),
        "mart_sales": Decimal("1.0000"),
        "mart_ops": Decimal("0.7500"),
        "mart_risk": Decimal("0.8500"),
        "exec_report": Decimal("1.0000"),
        "legacy_orphan": Decimal("0.1500"),
        "ghost_view": Decimal("0.7500"),
        "audit_extract": Decimal("1.0000"),
    }


def test_dimension_scores(inventory, settings, now):
    graph = build_graph(inventory, settings, now)
    by_id = _by_id(graph.assets)

    ops = by_id["mart_ops"].dimensions
    assert ops.documentation == Decimal("0.0000")
    assert ops.connectivity == Decimal("1.0000")
    assert ops.provenance == Decimal("1.0000")
    assert ops.freshness == Decimal("1.0000")
    assert ops.resilience == Decimal("1.0000")

    orphan = by_id["legacy_orphan"].dimensions
    assert orphan.documentation == Decimal("0.0000")
    assert orphan.connectivity == Decimal("0.0000")
    assert orphan.provenance == Decimal("0.0000")
    assert orphan.freshness == Decimal("0.0000")
    assert orphan.resilience == Decimal("1.0000")

    staging = by_id["staging"].dimensions
    assert staging.resilience == Decimal("0.0000")
    assert staging.freshness == Decimal("1.0000")

    risk = by_id["mart_risk"].dimensions
    assert risk.freshness == Decimal("0.0000")
    assert risk.resilience == Decimal("1.0000")

    ghost = by_id["ghost_view"].dimensions
    assert ghost.provenance == Decimal("0.0000")
    assert ghost.connectivity == Decimal("1.0000")


def test_status_classification(inventory, settings, now):
    graph = build_graph(inventory, settings, now)
    by_id = _by_id(graph.assets)
    assert by_id["raw_feed"].status == LineageStatus.HEALTHY
    assert by_id["mart_sales"].status == LineageStatus.HEALTHY
    assert by_id["exec_report"].status == LineageStatus.HEALTHY
    assert by_id["audit_extract"].status == LineageStatus.HEALTHY
    assert by_id["staging"].status == LineageStatus.DEGRADED
    assert by_id["mart_ops"].status == LineageStatus.DEGRADED
    assert by_id["mart_risk"].status == LineageStatus.DEGRADED
    assert by_id["ghost_view"].status == LineageStatus.DEGRADED
    assert by_id["legacy_orphan"].status == LineageStatus.FAILING


def test_sorted_worst_first(inventory, settings, now):
    graph = build_graph(inventory, settings, now)
    order = [r.asset_id for r in graph.assets]
    assert order == [
        "legacy_orphan",
        "ghost_view",
        "mart_ops",
        "mart_risk",
        "staging",
        "audit_extract",
        "exec_report",
        "mart_sales",
        "raw_feed",
    ]


def test_downstream_impact(inventory, settings, now):
    graph = build_graph(inventory, settings, now)
    by_id = _by_id(graph.assets)
    assert by_id["raw_feed"].downstream_impact == 5
    assert by_id["staging"].downstream_impact == 4
    assert by_id["mart_sales"].downstream_impact == 1
    assert by_id["mart_ops"].downstream_impact == 1
    assert by_id["mart_risk"].downstream_impact == 1
    assert by_id["exec_report"].downstream_impact == 0
    assert by_id["legacy_orphan"].downstream_impact == 0
    assert by_id["ghost_view"].downstream_impact == 1
    assert by_id["audit_extract"].downstream_impact == 0


def test_upstream_depth(inventory, settings, now):
    graph = build_graph(inventory, settings, now)
    by_id = _by_id(graph.assets)
    assert by_id["exec_report"].upstream_depth == 5
    assert by_id["mart_sales"].upstream_depth == 2
    assert by_id["mart_ops"].upstream_depth == 2
    assert by_id["mart_risk"].upstream_depth == 2
    assert by_id["staging"].upstream_depth == 1
    assert by_id["audit_extract"].upstream_depth == 1
    assert by_id["raw_feed"].upstream_depth == 0
    assert by_id["legacy_orphan"].upstream_depth == 0
    assert by_id["ghost_view"].upstream_depth == 0


def test_in_out_degrees(inventory, settings, now):
    graph = build_graph(inventory, settings, now)
    by_id = _by_id(graph.assets)
    assert by_id["exec_report"].in_degree == 3
    assert by_id["staging"].out_degree == 3
    assert by_id["ghost_view"].in_degree == 0  # dangling upstream not counted
    assert by_id["ghost_view"].out_degree == 1
    assert by_id["audit_extract"].in_degree == 1
    assert by_id["legacy_orphan"].in_degree == 0
    assert by_id["legacy_orphan"].out_degree == 0


def test_orphan_count(inventory, settings, now):
    graph = build_graph(inventory, settings, now)
    assert graph.orphan_count == 1
    by_id = _by_id(graph.assets)
    assert by_id["legacy_orphan"].is_orphan is True
    assert by_id["staging"].is_single_point is True


# --------------------------------------------------------------------------- #
# Gap detection                                                               #
# --------------------------------------------------------------------------- #


def test_gap_count_and_types(inventory, settings, now):
    graph = build_graph(inventory, settings, now)
    gaps = detect_gaps(graph, settings)
    assert len(gaps) == 7

    by_key = {(g.asset_id, g.gap_type): g.severity for g in gaps}
    assert by_key[("ghost_view", GapType.BROKEN_LINEAGE)] == Severity.CRITICAL
    assert by_key[("staging", GapType.SINGLE_POINT_DEPENDENCY)] == Severity.HIGH
    assert by_key[("legacy_orphan", GapType.ORPHAN_SOURCE)] == Severity.HIGH
    assert by_key[("legacy_orphan", GapType.ORPHAN_SINK)] == Severity.MEDIUM
    assert by_key[("legacy_orphan", GapType.UNDOCUMENTED)] == Severity.LOW
    assert by_key[("mart_risk", GapType.STALE_PROPAGATION)] == Severity.MEDIUM
    assert by_key[("mart_ops", GapType.UNDOCUMENTED)] == Severity.LOW


def test_gap_severity_totals(inventory, settings, now):
    graph = build_graph(inventory, settings, now)
    gaps = detect_gaps(graph, settings)
    tally: Dict[Severity, int] = {}
    for gap in gaps:
        tally[gap.severity] = tally.get(gap.severity, 0) + 1
    assert tally[Severity.CRITICAL] == 1
    assert tally[Severity.HIGH] == 2
    assert tally[Severity.MEDIUM] == 2
    assert tally[Severity.LOW] == 2


def test_gaps_sorted_by_severity(inventory, settings, now):
    graph = build_graph(inventory, settings, now)
    gaps = detect_gaps(graph, settings)
    assert gaps[0].severity == Severity.CRITICAL
    assert gaps[0].asset_id == "ghost_view"


def test_healthy_inventory_has_no_gaps(healthy_inventory, settings, now):
    graph = build_graph(healthy_inventory, settings, now)
    gaps = detect_gaps(graph, settings)
    assert gaps == []
    assert all(a.status == LineageStatus.HEALTHY for a in graph.assets)


# --------------------------------------------------------------------------- #
# Runbook proposals (propose-only)                                            #
# --------------------------------------------------------------------------- #


def test_proposals_shape_and_targets(inventory, settings, now):
    graph = build_graph(inventory, settings, now)
    gaps = detect_gaps(graph, settings)
    proposals = build_proposals(gaps, settings, "corr-xyz")
    assert len(proposals) == 5

    by_target: Dict[str, set] = {}
    for p in proposals:
        by_target.setdefault(p.target, set()).add(p.runbook_id)

    assert by_target["mart_ops"] == {"RB-LIN-DOCUMENT-LINEAGE-001"}
    assert by_target["legacy_orphan"] == {
        "RB-LIN-ARCHIVE-ORPHAN-001",
        "RB-LIN-DEPRECATE-UNUSED-001",
        "RB-LIN-DOCUMENT-LINEAGE-001",
    }
    assert by_target["ghost_view"] == {"RB-LIN-BACKFILL-UPSTREAM-001"}
    # Advisory-only gaps yield no proposal.
    assert "staging" not in by_target
    assert "mart_risk" not in by_target


def test_proposal_confirmation_phrases(inventory, settings, now):
    graph = build_graph(inventory, settings, now)
    gaps = detect_gaps(graph, settings)
    proposals = build_proposals(gaps, settings, "corr-xyz")
    for p in proposals:
        assert p.confirmation_phrase == (f"CONFIRM RUNBOOK EXECUTION: {p.runbook_id}")
        assert p.execution_tool == "runbooks_execute"
        assert p.correlation_id == "corr-xyz"


def test_proposals_dedup_per_target_runbook(settings):
    gaps = [
        # Two undocumented gaps on the same asset must collapse to one proposal.
        _gap("dup_asset", GapType.UNDOCUMENTED, Severity.LOW),
        _gap("dup_asset", GapType.UNDOCUMENTED, Severity.MEDIUM),
    ]
    proposals = build_proposals(gaps, settings, "c")
    assert len(proposals) == 1


# --------------------------------------------------------------------------- #
# Engine (signed report aggregates)                                           #
# --------------------------------------------------------------------------- #


def test_engine_report_aggregates(inventory, settings, signer, now):
    engine = LineageEngine(settings, signer)
    report = engine.analyze(inventory, "corr-1", now=now)
    assert report.asset_count == 9
    assert report.edge_count == 9
    assert report.orphan_count == 1
    assert report.failing_count == 1
    assert report.all_assets_ready is False
    assert len(report.gaps) == 7
    assert len(report.proposals) == 5
    assert report.correlation_id == "corr-1"
    assert report.generated_at == now
    assert report.lick_signature is not None
    assert report.lick_signature["keyId"] == "lin-lick-dev"
    assert report.lick_signature["algorithm"] == "HMAC-SHA256"


def test_engine_signature_verifies(inventory, settings, signer, now):
    engine = LineageEngine(settings, signer)
    report = engine.analyze(inventory, "corr-2", now=now)
    signable = report.model_dump(mode="json", by_alias=True, exclude={"lick_signature"})
    sig = report.lick_signature
    signature = LickSignature(
        signature=sig["signature"],
        timestamp=sig["timestamp"],
        nonce=sig["nonce"],
        key_id=sig["keyId"],
    )
    assert signer.verify(signable, signature) is True


def test_engine_healthy_report(healthy_inventory, settings, signer, now):
    engine = LineageEngine(settings, signer)
    report = engine.analyze(healthy_inventory, "corr-3", now=now)
    assert report.all_assets_ready is True
    assert report.failing_count == 0
    assert report.gaps == []
    assert report.proposals == []


# --------------------------------------------------------------------------- #
# LICK signing                                                                #
# --------------------------------------------------------------------------- #


def test_lick_sign_and_verify(signer):
    payload = {"b": 2, "a": 1}
    sig = signer.sign(payload)
    assert sig.key_id == "lin-lick-dev"
    assert signer.verify(payload, sig) is True


def test_lick_tamper_detected(signer):
    payload = {"a": 1}
    sig = signer.sign(payload)
    assert signer.verify({"a": 2}, sig) is False


def test_lick_disabled_raises():
    disabled = Settings(lick_allow_dev_key=False)
    signer = LickSigner(disabled)
    assert signer.enabled is False
    with pytest.raises(SecurityError) as exc:
        signer.sign({"a": 1})
    assert exc.value.code == "LICK_KEY_NOT_PROVISIONED"
    assert exc.value.http_status == 503


# --------------------------------------------------------------------------- #
# JWT verification                                                            #
# --------------------------------------------------------------------------- #


def test_jwt_not_enforced_is_anonymous(settings):
    verifier = JwtVerifier(settings)
    assert verifier.enforced is False
    claims = verifier.verify(None)
    assert claims["sub"] == "anonymous"
    assert claims["_verified"] is False


def test_jwt_missing_raises():
    verifier = JwtVerifier(Settings(auth_enforce=True))
    with pytest.raises(SecurityError) as exc:
        verifier.verify(None)
    assert exc.value.code == "JWT_MISSING"
    assert exc.value.http_status == 401


def test_jwt_no_key_raises():
    verifier = JwtVerifier(Settings(auth_enforce=True, jwt_public_key=""))
    with pytest.raises(SecurityError) as exc:
        verifier.verify("a.b.c")
    assert exc.value.code == "JWT_KEY_NOT_PROVISIONED"
    assert exc.value.http_status == 503


# --------------------------------------------------------------------------- #
# Upstream client                                                             #
# --------------------------------------------------------------------------- #


def test_upstream_not_configured_raises(settings):
    client = UpstreamClient(settings)
    assert client.configured is False
    with pytest.raises(UpstreamError) as exc:
        client.snapshot("corr-1")
    assert exc.value.code == "UPSTREAM_NOT_CONFIGURED"
    assert exc.value.http_status == 503


def test_upstream_parse_list():
    payload = [
        {"assetId": "a", "assetType": "source", "documented": True},
        {"assetId": "b", "assetType": "report", "documented": True},
    ]
    inv = UpstreamClient.parse_inventory(payload)
    assert isinstance(inv, LineageInventory)
    assert len(inv.assets) == 2
    assert inv.assets[0].asset_id == "a"


def test_upstream_parse_dict():
    payload = {
        "source": "svc",
        "assets": [{"assetId": "a", "documented": True}],
        "edges": [{"upstream": "a", "downstream": "b"}],
    }
    inv = UpstreamClient.parse_inventory(payload)
    assert isinstance(inv, LineageInventory)
    assert len(inv.assets) == 1
    assert len(inv.edges) == 1


def test_upstream_bad_shape_raises():
    with pytest.raises(UpstreamError) as exc:
        UpstreamClient.parse_inventory("not-json")
    assert exc.value.code == "UPSTREAM_HTTP_ERROR"


def _gap(asset_id: str, gap_type: GapType, severity: Severity):
    from lin.models import LineageGap

    return LineageGap(
        asset_id=asset_id,
        gap_type=gap_type,
        severity=severity,
        detail="test",
    )
