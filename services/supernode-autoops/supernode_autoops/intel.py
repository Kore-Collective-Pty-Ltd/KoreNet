"""KoreNode Intelligence Engine (OmegaPrime Wave 006).

Read-only intelligence layer over the SuperNode estate: merges the desired-state
registry, the Part XXI certification matrix and (optionally) the infrastructure
state snapshot into a single machine-readable assessment — per-node certification
coverage, outstanding evidence dimensions, stage progress, estate rollups and a
dimension-gap heatmap.

Doctrine (same as the controller):

- **Read-only.** Computes and reports; never mutates registry, matrix, cluster
  or money movement. Certification stays evidence-computed — the engine never
  self-certifies and never upgrades a status.
- **Fail-closed inputs.** Registry/matrix loading reuses the controller's
  validators, so malformed desired state raises rather than producing a report
  that pretends the estate is healthier than it is.
- **Honest gaps.** ``NOT_EVIDENCED`` dimensions count as gaps; missing matrix
  data is reported as unknown, not zero-risk.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from .controller import load_matrix, load_registry

SCHEMA = "korenet.korenode-intelligence/v1"

# Certification dimensions are ordered by the matrix; risk weights reflect how
# late in the federation lifecycle a gap sits (banking/settlement/production
# gaps weigh heavier than early discovery gaps).
def _dim_weight(dim: str) -> float:
    late = {"Banking", "Settlement", "Audit", "Observability", "Resilience",
            "Governance", "Production", "Omega"}
    mid = {"Enrollment", "Trust", "Federation", "Services", "Data", "Events",
           "AI", "Memory"}
    return 3.0 if dim in late else (2.0 if dim in mid else 1.0)


def _node_intel(registry_node: Dict[str, Any],
                matrix_node: Optional[Dict[str, Any]],
                state_node: Optional[Dict[str, Any]],
                all_dims: Optional[List[str]] = None) -> Dict[str, Any]:
    dims: Dict[str, str] = {}
    if matrix_node:
        dims = matrix_node.get("dimensions") or {}
    if not dims and all_dims:
        # Node absent from the matrix: every canonical dimension is an
        # unevidenced gap — unknown is reported as gap, never as pass.
        dims = {d: "NOT_EVIDENCED" for d in all_dims}
    total = len(dims) or 22  # matrix dimension count when node row missing
    passed = sum(1 for v in dims.values() if v == "PASS")
    outstanding = [d for d, v in dims.items() if v != "PASS"]
    weighted_gap = sum(_dim_weight(d) for d in outstanding)
    max_gap = sum(_dim_weight(d) for d in dims) or float(total)
    coverage = round(100.0 * passed / total, 1) if total else 0.0

    certification = (matrix_node or {}).get("certification") or "NOT_CERTIFIED"
    status = (matrix_node or registry_node).get("status") or "UNKNOWN"

    if not dims:
        tier = "UNKNOWN"  # no matrix data at all — never report as healthy
    elif coverage >= 80 and certification != "CERTIFIED":
        tier = "NEAR_CERTIFIED"
    elif weighted_gap >= 0.6 * max_gap:
        tier = "HIGH_RISK"
    elif weighted_gap >= 0.35 * max_gap:
        tier = "ELEVATED"
    else:
        tier = "ON_TRACK"

    out = {
        "id": registry_node.get("id"),
        "displayName": (matrix_node or {}).get("displayName")
                       or registry_node.get("displayName"),
        "category": (matrix_node or registry_node).get("category"),
        "hosting": (matrix_node or registry_node).get("hosting")
                   or registry_node.get("hosting"),
        "status": status,
        "certification": certification,
        "dimensionsTotal": total,
        "dimensionsPassed": passed,
        "coveragePct": coverage,
        "outstandingDimensions": outstanding,
        "weightedGap": round(weighted_gap, 2),
        "riskTier": tier,
    }
    if state_node:
        out["stage"] = state_node.get("currentStage")
        out["nextStage"] = state_node.get("nextStage")
        waiting = state_node.get("waitingOn") or {}
        out["waitingOn"] = waiting.get("owner")
    return out


def compute_intelligence(registry: Dict[str, Any],
                         matrix: Optional[Dict[str, Any]],
                         state: Optional[Dict[str, Any]] = None
                         ) -> Dict[str, Any]:
    """Pure computation — inputs are already-loaded documents."""
    reg_nodes = {n.get("id"): n for n in registry.get("nodes", [])}
    mat_nodes = {n.get("id"): n for n in (matrix or {}).get("nodes", [])}
    st_nodes = {n.get("id"): n for n in (state or {}).get("nodes", [])}
    all_dims = (matrix or {}).get("dimensions") or []

    node_ids = sorted(set(reg_nodes) | set(mat_nodes))
    nodes = [
        _node_intel(reg_nodes.get(nid, {"id": nid}),
                    mat_nodes.get(nid), st_nodes.get(nid), all_dims)
        for nid in node_ids
    ]

    by_tier: Dict[str, int] = {}
    by_cert: Dict[str, int] = {}
    by_status: Dict[str, int] = {}
    dim_gaps: Dict[str, int] = {}
    for n in nodes:
        by_tier[n["riskTier"]] = by_tier.get(n["riskTier"], 0) + 1
        by_cert[n["certification"]] = by_cert.get(n["certification"], 0) + 1
        by_status[n["status"]] = by_status.get(n["status"], 0) + 1
        for d in n["outstandingDimensions"]:
            dim_gaps[d] = dim_gaps.get(d, 0) + 1

    total_dims = sum(n["dimensionsTotal"] for n in nodes) or 1
    total_passed = sum(n["dimensionsPassed"] for n in nodes)
    top_risk = sorted(nodes, key=lambda n: (-n["weightedGap"], n["id"]))[:10]

    return {
        "schema": SCHEMA,
        "generatedAt": datetime.now(timezone.utc).isoformat(),
        "estate": {
            "nodes": len(nodes),
            "certified": by_cert.get("CERTIFIED", 0),
            "certificationCoveragePct": round(
                100.0 * total_passed / total_dims, 1),
            "byCertification": by_cert,
            "byStatus": by_status,
            "byRiskTier": by_tier,
        },
        "dimensionGaps": dict(sorted(dim_gaps.items(),
                                    key=lambda kv: -kv[1])),
        "topRiskNodes": [
            {"id": n["id"], "riskTier": n["riskTier"],
             "coveragePct": n["coveragePct"], "status": n["status"]}
            for n in top_risk
        ],
        "nodes": nodes,
    }


def load_state(path: Optional[Path]) -> Optional[Dict[str, Any]]:
    if not path:
        return None
    p = Path(path)
    if not p.exists():
        return None
    try:
        data = json.loads(p.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return data if isinstance(data, dict) else None


def run_intel(registry_path: Path, matrix_path: Optional[Path],
              state_path: Optional[Path] = None) -> Dict[str, Any]:
    registry = load_registry(Path(registry_path))
    matrix = load_matrix(Path(matrix_path) if matrix_path else None)
    state = load_state(state_path)
    return compute_intelligence(registry, matrix, state)
