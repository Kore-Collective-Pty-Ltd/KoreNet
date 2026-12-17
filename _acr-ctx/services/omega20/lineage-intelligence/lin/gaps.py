"""Lineage gap detection.

Inspects a scored lineage graph and emits a deterministic, severity-ordered
list of lineage gaps: orphan sources/sinks, broken (dangling) lineage,
undocumented assets, stale propagation and single-point dependencies. Severity
is escalated by blast radius (transitive downstream impact) where relevant.
"""

from __future__ import annotations

from typing import Dict, List

from .config import Settings
from .graph import LineageGraph
from .models import GapType, LineageGap, Severity

_SEVERITY_ORDER = {
    Severity.CRITICAL: 0,
    Severity.HIGH: 1,
    Severity.MEDIUM: 2,
    Severity.LOW: 3,
}


def detect_gaps(graph: LineageGraph, settings: Settings) -> List[LineageGap]:
    """Return all lineage gaps for the graph, sorted by severity then asset."""

    stale_by_id: Dict[str, bool] = {a.asset_id: a.stale for a in graph.assets}
    threshold = settings.high_impact_threshold
    gaps: List[LineageGap] = []

    for asset_id, node in graph.nodes.items():
        impact = node.downstream_impact
        high_impact = impact >= threshold

        if node.orphan_source:
            severity = Severity.CRITICAL if high_impact else Severity.HIGH
            gaps.append(
                LineageGap(
                    asset_id=asset_id,
                    gap_type=GapType.ORPHAN_SOURCE,
                    severity=severity,
                    detail=(
                        f"Asset '{asset_id}' has no upstream lineage and its "
                        f"type is not a recognised source "
                        f"(downstream impact {impact})."
                    ),
                )
            )

        if node.orphan_sink:
            severity = Severity.HIGH if node.in_degree >= 1 else Severity.MEDIUM
            gaps.append(
                LineageGap(
                    asset_id=asset_id,
                    gap_type=GapType.ORPHAN_SINK,
                    severity=severity,
                    detail=(
                        f"Asset '{asset_id}' has no downstream consumers and "
                        f"its type is not a recognised terminal output."
                    ),
                )
            )

        if node.has_dangling_upstream or node.has_dangling_downstream:
            gaps.append(
                LineageGap(
                    asset_id=asset_id,
                    gap_type=GapType.BROKEN_LINEAGE,
                    severity=Severity.CRITICAL,
                    detail=(
                        f"Asset '{asset_id}' references a lineage neighbour "
                        f"that is absent from the inventory (dangling edge)."
                    ),
                )
            )

        if not node.asset.documented:
            severity = Severity.MEDIUM if high_impact else Severity.LOW
            gaps.append(
                LineageGap(
                    asset_id=asset_id,
                    gap_type=GapType.UNDOCUMENTED,
                    severity=severity,
                    detail=(
                        f"Asset '{asset_id}' is undocumented "
                        f"(downstream impact {impact})."
                    ),
                )
            )

        if stale_by_id.get(asset_id, False) and node.out_degree > 0:
            severity = Severity.HIGH if high_impact else Severity.MEDIUM
            gaps.append(
                LineageGap(
                    asset_id=asset_id,
                    gap_type=GapType.STALE_PROPAGATION,
                    severity=severity,
                    detail=(
                        f"Asset '{asset_id}' is stale but propagates to "
                        f"{node.out_degree} downstream consumer(s)."
                    ),
                )
            )

        if node.is_single_point:
            severity = Severity.CRITICAL if high_impact else Severity.HIGH
            gaps.append(
                LineageGap(
                    asset_id=asset_id,
                    gap_type=GapType.SINGLE_POINT_DEPENDENCY,
                    severity=severity,
                    detail=(
                        f"Asset '{asset_id}' is the sole upstream for "
                        f"{node.out_degree} consumer(s) — a single point of "
                        f"dependency."
                    ),
                )
            )

    gaps.sort(key=lambda g: (_SEVERITY_ORDER[g.severity], g.asset_id))
    return gaps
